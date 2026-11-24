"""Service domain Booking & Ticket: logika bisnis, transaksi atomic, pembatalan, dan expiry."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from psycopg import Connection
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.enums import BookingStatus, ShowtimeStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.database.connection import record_staff_action, require_permission
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets, Ticket
from cinema_ticketing.modules.bookings.repository import BookingRepository, TicketRepository
from cinema_ticketing.modules.bookings.validators import (
    DEFAULT_EXPIRATION_MINUTES,
    generate_booking_code,
    validate_booking_code,
    validate_expiration_minutes,
    validate_seat_selection,
)
from cinema_ticketing.modules.cinemas.repository import SeatRepository
from cinema_ticketing.modules.cinemas.service import require_active_studio
from cinema_ticketing.modules.customers.repository import CustomerRepository
from cinema_ticketing.modules.customers.validators import validate_id
from cinema_ticketing.modules.movies.models import Showtime
from cinema_ticketing.modules.movies.repository import ShowtimeRepository
from cinema_ticketing.shared.limits import MAX_MONEY_AMOUNT
from cinema_ticketing.shared.service import ReadService


class TicketService(ReadService[Ticket]):
    """Service untuk membaca data tiket bioskop (subclass dari ReadService[Ticket])."""

    repository_type = TicketRepository
    read_permission = Permission.BOOKING_READ

    def list_by_booking(self, booking_id: int) -> list[Ticket]:
        """Mengambil seluruh tiket yang terkait dengan suatu pemesanan."""
        with self._database.transaction(Permission.BOOKING_READ) as connection:
            return self.repository_type(connection).list_by_booking(booking_id)

    def list_by_showtime(self, showtime_id: int) -> list[Ticket]:
        """Mengambil seluruh tiket yang terdaftar pada suatu jadwal penayangan film."""
        with self._database.transaction(Permission.BOOKING_READ) as connection:
            return self.repository_type(connection).list_by_showtime(showtime_id)


class BookingService(ReadService[Booking]):
    """Aturan siklus hidup pemesanan dan tiket."""

    repository_type = BookingRepository
    read_permission = Permission.BOOKING_READ
    ticket_repository_type = TicketRepository

    def create_reservation(
        self,
        customer_id: int | None,
        showtime_id: int,
        seat_ids: list[int],
        *,
        expires_in_minutes: int = DEFAULT_EXPIRATION_MINUTES,
        booking_code: str | None = None,
        expected_total: Decimal | None = None,
    ) -> BookingWithTickets:
        """Buat booking PENDING dan tiket RESERVED dalam satu transaksi."""
        valid_seats = validate_seat_selection(seat_ids)
        valid_minutes = validate_expiration_minutes(expires_in_minutes)
        if customer_id is not None:
            validate_id(customer_id)
        code = (
            validate_booking_code(booking_code)
            if booking_code is not None
            else generate_booking_code()
        )

        try:
            with self._database.transaction(Permission.BOOKING_WRITE) as connection:
                showtime_repo = ShowtimeRepository(connection)
                seat_repo = SeatRepository(connection)
                booking_repo = self.repository_type(connection)
                ticket_repo = self.ticket_repository_type(connection)

                if customer_id is not None:
                    customer = CustomerRepository(connection).get_for_share(customer_id)
                    if customer is None:
                        raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
                    if not customer.is_active:
                        raise ConflictError(f"Pelanggan dengan ID {customer_id} sedang nonaktif.")

                showtime = showtime_repo.get(showtime_id)
                if showtime is None:
                    raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")
                showtime = self._lock_showtime_at_active_venue(connection, showtime)
                if showtime.status != ShowtimeStatus.SCHEDULED:
                    raise ConflictError(
                        f"Jadwal penayangan berstatus {showtime.status.value}, "
                        "tiket tidak dapat dipesan."
                    )
                if showtime.starts_at <= datetime.now(UTC):
                    raise ConflictError("Jadwal penayangan sudah dimulai atau telah lewat.")
                total_amount = showtime.base_price * Decimal(len(valid_seats))
                if total_amount <= 0:
                    raise ValidationError("Reservasi Rp0 tidak didukung. Pilih jadwal berbayar.")
                if total_amount > MAX_MONEY_AMOUNT:
                    raise ValidationError("Total booking melebihi batas nominal yang didukung.")
                if expected_total is not None and total_amount != expected_total:
                    raise ConflictError("Harga berubah. Muat ulang jadwal dan pilih kursi kembali.")

                seats = seat_repo.get_many(valid_seats, shared=True)
                seat_map = {s.seat_id: s for s in seats}

                for sid in valid_seats:
                    if sid not in seat_map:
                        raise NotFoundError(f"Kursi dengan ID {sid} tidak ditemukan.")
                    seat = seat_map[sid]
                    if not seat.is_active:
                        raise ConflictError(f"Kursi ID {sid} sedang nonaktif.")
                    if seat.studio_id != showtime.studio_id:
                        raise ConflictError(
                            f"Kursi ID {sid} berada di studio ID {seat.studio_id}, "
                            f"bukan studio jadwal ({showtime.studio_id})."
                        )

                booking_repo.expire_pending(
                    datetime.now(UTC), showtime_id=showtime_id, seat_ids=valid_seats
                )
                active_seats = ticket_repo.get_active_seat_ids(showtime_id, valid_seats)
                if active_seats:
                    raise ConflictError(
                        f"Kursi {sorted(active_seats)} sudah dipesan untuk jadwal ini."
                    )

                now = datetime.now(UTC)
                if showtime.starts_at <= now:
                    raise ConflictError("Jadwal penayangan sudah dimulai atau telah lewat.")
                expires_at = min(now + timedelta(minutes=valid_minutes), showtime.starts_at)

                booking = booking_repo.create(
                    customer_id=customer_id,
                    booking_code=code,
                    total_amount=total_amount,
                    expires_at=expires_at,
                    status=BookingStatus.PENDING,
                )

                # Harga tiket mengikuti harga saat reservasi dibuat.
                seat_prices = [(sid, showtime.base_price) for sid in valid_seats]
                tickets = ticket_repo.batch_create(
                    booking_id=booking.booking_id,
                    showtime_id=showtime_id,
                    seat_prices=seat_prices,
                    status=TicketStatus.RESERVED,
                )
                record_staff_action(connection, "booking.create", booking.id)

                return BookingWithTickets(booking=booking, tickets=tickets)

        except UniqueViolation as exc:
            constraint = getattr(exc.diag, "constraint_name", "")
            if constraint == "uq_tickets_active_showtime_seat":
                raise ConflictError(
                    "Salah satu atau lebih kursi yang dipilih telah dipesan pengguna lain."
                ) from exc
            if constraint == "uq_bookings_code":
                raise ConflictError(f"Kode booking '{code}' sudah pernah digunakan.") from exc
            raise ConflictError("Operasi pemesanan melanggar batasan keunikan data.") from exc
        except CheckViolation as exc:
            message = getattr(exc.diag, "message_primary", "") or str(exc)
            raise ConflictError(f"Pelanggaran batasan data tiket: {message}") from exc
        except ForeignKeyViolation as exc:
            raise NotFoundError("Data relasi (pelanggan, jadwal, atau kursi) tidak valid.") from exc

    def get_detail(self, booking_id: int) -> BookingWithTickets:
        """Mengambil data booking beserta daftar tiketnya."""
        with self._database.transaction(Permission.BOOKING_READ) as connection:
            booking = self.repository_type(connection).get(booking_id)
            if booking is None:
                raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")
            tickets = self.ticket_repository_type(connection).list_by_booking(booking_id)
            return BookingWithTickets(booking=booking, tickets=tickets)

    def get_by_code(self, booking_code: str) -> BookingWithTickets:
        """Mencari booking berdasarkan kode unik."""
        code = validate_booking_code(booking_code)
        with self._database.transaction(Permission.BOOKING_READ) as connection:
            booking = self.repository_type(connection).get_by_code(code)
            if booking is None:
                raise NotFoundError(f"Booking dengan kode '{code}' tidak ditemukan.")
            tickets = self.ticket_repository_type(connection).list_by_booking(booking.booking_id)
            return BookingWithTickets(booking=booking, tickets=tickets)

    def list_by_customer(
        self, customer_id: int, *, limit: int = 100, offset: int = 0
    ) -> list[Booking]:
        """Mengambil riwayat booking milik seorang pelanggan."""
        with self._database.transaction(Permission.BOOKING_READ) as connection:
            return self.repository_type(connection).list_by_customer(
                customer_id, limit=limit, offset=offset
            )

    def list_by_status(
        self, status: BookingStatus | str, *, limit: int = 100, offset: int = 0
    ) -> list[Booking]:
        """Mengambil daftar pemesanan berdasarkan status (PENDING, PAID, CANCELLED, EXPIRED)."""
        valid_status = BookingStatus(status)
        with self._database.transaction(Permission.BOOKING_READ) as connection:
            return self.repository_type(connection).list_by_status(
                valid_status, limit=limit, offset=offset
            )

    def cancel_reservation(self, booking_id: int) -> BookingWithTickets:
        """Membatalkan reservasi booking (PENDING) dan membebaskan kursi tiket."""
        with self._database.transaction(Permission.BOOKING_WRITE) as connection:
            booking_repo = self.repository_type(connection)
            ticket_repo = self.ticket_repository_type(connection)

            booking = booking_repo.get(booking_id)
            if booking is None:
                raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")

            if booking.status == BookingStatus.PAID:
                raise ConflictError("Booking yang sudah dibayar (PAID) tidak dapat dibatalkan.")
            if booking.status == BookingStatus.EXPIRED:
                raise ConflictError("Booking sudah kadaluarsa (EXPIRED), tidak dapat dibatalkan.")
            if booking.status == BookingStatus.CANCELLED:
                tickets = ticket_repo.list_by_booking(booking_id)
                return BookingWithTickets(booking=booking, tickets=tickets)

            updated_booking = booking_repo.update_status(
                booking_id, BookingStatus.CANCELLED, expected_status=BookingStatus.PENDING
            )
            if updated_booking is None:
                raise ConflictError("Status booking telah berubah oleh proses lain.")

            ticket_repo.update_status_by_booking(booking_id, TicketStatus.CANCELLED)
            tickets = ticket_repo.list_by_booking(booking_id)
            record_staff_action(connection, "booking.cancel", booking_id)
            return BookingWithTickets(booking=updated_booking, tickets=tickets)

    def expire_booking(
        self, booking_id: int, *, reference_time: datetime | None = None
    ) -> BookingWithTickets:
        """Mengakhiri masa berlaku reservasi yang telah melewati batas waktu expires_at."""
        now = reference_time or datetime.now(UTC)
        with self._database.transaction(Permission.BOOKING_EXPIRE) as connection:
            booking_repo = self.repository_type(connection)
            ticket_repo = self.ticket_repository_type(connection)

            booking = booking_repo.get(booking_id)
            if booking is None:
                raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")

            if booking.status == BookingStatus.PAID:
                raise ConflictError("Booking yang sudah dibayar tidak dapat dikadaluarsakan.")
            if booking.status == BookingStatus.CANCELLED:
                raise ConflictError("Booking yang sudah dibatalkan tidak dapat dikadaluarsakan.")
            if booking.status == BookingStatus.EXPIRED:
                tickets = ticket_repo.list_by_booking(booking_id)
                return BookingWithTickets(booking=booking, tickets=tickets)

            if booking.expires_at > now:
                raise ConflictError("Waktu reservasi booking belum melewati batas kedaluwarsa.")

            updated_booking = booking_repo.update_status(
                booking_id, BookingStatus.EXPIRED, expected_status=BookingStatus.PENDING
            )
            if updated_booking is None:
                raise ConflictError("Status booking telah berubah oleh proses lain.")

            ticket_repo.update_status_by_booking(booking_id, TicketStatus.EXPIRED)
            tickets = ticket_repo.list_by_booking(booking_id)
            record_staff_action(connection, "booking.expire", booking_id)
            return BookingWithTickets(booking=updated_booking, tickets=tickets)

    def expire_stale_bookings(
        self, *, reference_time: datetime | None = None, limit: int = 100
    ) -> int:
        """Akhiri hingga limit reservasi yang sudah kedaluwarsa."""
        with self._database.transaction(Permission.BOOKING_EXPIRE) as connection:
            total = self.repository_type(connection).expire_pending(
                reference_time or datetime.now(UTC), limit=limit
            )
            if total:
                record_staff_action(connection, "booking.expire_batch")
            return total

    def validate_payable(
        self, booking_id: int, *, reference_time: datetime | None = None
    ) -> Booking:
        """Periksa jadwal, status booking, dan batas waktu reservasi."""
        with self._database.transaction(Permission.PAYMENT) as connection:
            return self._require_payable(connection, booking_id, reference_time=reference_time)

    def payment_preview(self, booking_id: int) -> tuple[Booking, str | None]:
        with self._database.transaction(Permission.PAYMENT) as connection:
            try:
                return self._require_payable(connection, booking_id), None
            except ConflictError as exc:
                booking = self.repository_type(connection).get(booking_id)
                if booking is None:
                    raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.") from exc
                return booking, str(exc)

    @staticmethod
    def _lock_showtime_at_active_venue(connection: Connection, showtime: Showtime) -> Showtime:
        require_active_studio(connection, showtime.studio_id)
        locked = ShowtimeRepository(connection).get_for_reservation(showtime.id)
        if locked is None or locked.studio_id != showtime.studio_id:
            raise ConflictError("Lokasi jadwal telah berubah. Muat ulang jadwal.")
        return locked

    @classmethod
    def _lock_for_payment(
        cls, connection: Connection, booking_id: int
    ) -> tuple[Booking, Showtime | None]:
        # Bioskop, studio, jadwal, kursi, lalu booking.
        showtime = ShowtimeRepository(connection).get_for_payment(booking_id, shared=False)
        if showtime is not None:
            showtime = cls._lock_showtime_at_active_venue(connection, showtime)
            tickets = cls.ticket_repository_type(connection).list_by_booking(booking_id)
            seats = SeatRepository(connection).get_many(
                [ticket.seat_id for ticket in tickets], shared=True
            )
            if len(seats) != len(tickets) or any(
                not seat.is_active or seat.studio_id != showtime.studio_id for seat in seats
            ):
                raise ConflictError("Kursi pada booking sudah tidak tersedia.")
        booking = cls.repository_type(connection).lock(booking_id)
        if booking is None:
            raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")
        return booking, showtime

    @staticmethod
    def _check_payable(booking: Booking, showtime: Showtime | None, now: datetime) -> None:
        if booking.status != BookingStatus.PENDING:
            raise ConflictError(f"Booking berstatus {booking.status.value}, tidak dapat dibayar.")
        if booking.expires_at <= now:
            raise ConflictError("Masa reservasi booking telah kedaluwarsa.")
        if booking.total_amount <= 0:
            raise ConflictError("Pembayaran booking Rp0 tidak didukung.")
        if showtime is None or showtime.status != ShowtimeStatus.SCHEDULED:
            raise ConflictError("Jadwal penayangan tidak dapat dibayar.")
        if showtime.starts_at <= now:
            raise ConflictError("Jadwal penayangan sudah dimulai atau telah lewat.")

    @classmethod
    def require_payable(
        cls, connection: Connection, booking_id: int, *, reference_time: datetime | None = None
    ) -> Booking:
        require_permission(connection, Permission.PAYMENT)
        return cls._require_payable(connection, booking_id, reference_time=reference_time)

    @classmethod
    def _require_payable(
        cls, connection: Connection, booking_id: int, *, reference_time: datetime | None = None
    ) -> Booking:
        booking, showtime = cls._lock_for_payment(connection, booking_id)
        cls._check_payable(booking, showtime, reference_time or datetime.now(UTC))
        return booking

    @classmethod
    def issue_paid_booking(
        cls, connection: Connection, booking: Booking, *, paid_at: datetime
    ) -> BookingWithTickets:
        """Periksa ulang kelayakan sebelum menerbitkan tiket."""
        return cls.mark_paid(connection, booking.id, paid_at=paid_at)

    @classmethod
    def _issue_paid_booking(
        cls, connection: Connection, booking: Booking, *, paid_at: datetime
    ) -> BookingWithTickets:
        """Terbitkan tiket untuk booking terkunci setelah pembayaran sukses tercatat."""
        booking_repo = cls.repository_type(connection)
        ticket_repo = cls.ticket_repository_type(connection)
        booking_id = booking.booking_id
        updated_booking = booking_repo.mark_paid(booking_id)
        if updated_booking is None:
            raise ConflictError("Status booking telah berubah oleh proses lain.")

        ticket_repo.update_status_by_booking(booking_id, TicketStatus.ISSUED, issued_at=paid_at)
        tickets = ticket_repo.list_by_booking(booking_id)
        record_staff_action(connection, "ticket.issue", booking_id)
        return BookingWithTickets(booking=updated_booking, tickets=tickets)

    @classmethod
    def mark_paid(
        cls, connection: Connection, booking_id: int, *, paid_at: datetime | None = None
    ) -> BookingWithTickets:
        """Konfirmasi booking dengan pembayaran sukses yang sudah tercatat."""
        require_permission(connection, Permission.PAYMENT)
        return cls._mark_paid(connection, booking_id, paid_at=paid_at)

    @classmethod
    def _mark_paid(
        cls, connection: Connection, booking_id: int, *, paid_at: datetime | None = None
    ) -> BookingWithTickets:
        existing = cls.repository_type(connection).get(booking_id)
        if existing is not None and existing.status == BookingStatus.PAID:
            tickets = cls.ticket_repository_type(connection).list_by_booking(booking_id)
            return BookingWithTickets(booking=existing, tickets=tickets)
        booking, showtime = cls._lock_for_payment(connection, booking_id)
        if booking.status == BookingStatus.PAID:
            tickets = cls.ticket_repository_type(connection).list_by_booking(booking_id)
            return BookingWithTickets(booking=booking, tickets=tickets)
        cls._check_payable(booking, showtime, datetime.now(UTC))
        payment_at = cls.repository_type(connection).successful_payment_time(booking_id)
        if payment_at is None:
            raise ConflictError("Pembayaran sukses harus tercatat sebelum tiket diterbitkan.")
        if paid_at is not None and paid_at != payment_at:
            raise ValidationError("Waktu penerbitan harus sama dengan waktu pembayaran tercatat.")
        cls.validate_recorded_payment_time(booking, payment_at)
        return cls._issue_paid_booking(connection, booking, paid_at=payment_at)

    @staticmethod
    def validate_recorded_payment_time(
        booking: Booking, paid_at: datetime, *, reference_time: datetime | None = None
    ) -> None:
        now = reference_time if reference_time is not None else datetime.now(UTC)
        if paid_at.utcoffset() is None or not booking.created_at <= paid_at <= now:
            raise ValidationError(
                "Waktu pembayaran harus antara waktu booking dibuat dan sekarang."
            )
        if paid_at >= booking.expires_at:
            raise ValidationError("Waktu pembayaran harus sebelum batas kedaluwarsa reservasi.")

    def confirm_payment(
        self, booking_id: int, *, paid_at: datetime | None = None
    ) -> BookingWithTickets:
        """Konfirmasi pembayaran yang sudah tercatat dalam transaksi tersendiri."""
        with self._database.transaction(Permission.PAYMENT) as connection:
            return self._mark_paid(connection, booking_id, paid_at=paid_at)
