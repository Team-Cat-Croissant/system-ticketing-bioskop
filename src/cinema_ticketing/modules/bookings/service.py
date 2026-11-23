"""Service domain Booking & Ticket: logika bisnis, transaksi atomic, pembatalan, dan expiry."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from psycopg import Connection
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from cinema_ticketing.core.enums import BookingStatus, ShowtimeStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError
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
from cinema_ticketing.modules.customers.repository import CustomerRepository
from cinema_ticketing.modules.movies.repository import ShowtimeRepository
from cinema_ticketing.shared.service import ReadService


class TicketService(ReadService[Ticket]):
    """Service untuk membaca data tiket bioskop (subclass dari ReadService[Ticket])."""

    repository_type = TicketRepository

    def list_by_booking(self, booking_id: int) -> list[Ticket]:
        """Mengambil seluruh tiket yang terkait dengan suatu pemesanan."""
        with self._database.transaction() as connection:
            return self.repository_type(connection).list_by_booking(booking_id)

    def list_by_showtime(self, showtime_id: int) -> list[Ticket]:
        """Mengambil seluruh tiket yang terdaftar pada suatu jadwal penayangan film."""
        with self._database.transaction() as connection:
            return self.repository_type(connection).list_by_showtime(showtime_id)


class BookingService(ReadService[Booking]):
    """Service utama untuk mengelola siklus hidup pemesanan dan tiket.

    Subclass ReadService[Booking] yang mengenkapsulasi transaksi atomic (ACID)
    serta koordinasi antarmodul (Customer, Showtime, Seat).
    """

    repository_type = BookingRepository
    ticket_repository_type = TicketRepository

    def create_reservation(
        self,
        customer_id: int,
        showtime_id: int,
        seat_ids: list[int],
        *,
        expires_in_minutes: int = DEFAULT_EXPIRATION_MINUTES,
        booking_code: str | None = None,
    ) -> BookingWithTickets:
        """Membuat reservasi booking (PENDING) dan tiket (RESERVED) secara atomik.

        Exception apa pun akan membatalkan seluruh perubahan (ACID Rollback).
        """
        valid_seats = validate_seat_selection(seat_ids)
        valid_minutes = validate_expiration_minutes(expires_in_minutes)
        code = (
            validate_booking_code(booking_code)
            if booking_code is not None
            else generate_booking_code()
        )

        try:
            with self._database.transaction() as connection:
                customer_repo = CustomerRepository(connection)
                showtime_repo = ShowtimeRepository(connection)
                seat_repo = SeatRepository(connection)
                booking_repo = self.repository_type(connection)
                ticket_repo = self.ticket_repository_type(connection)

                # 1. Validasi keberadaan dan keaktifan pelanggan lewat CustomerRepository
                customer = customer_repo.get(customer_id)
                if customer is None:
                    raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
                if not getattr(customer, "is_active", True):
                    raise ConflictError(f"Pelanggan dengan ID {customer_id} sedang nonaktif.")

                # 2. Validasi jadwal penayangan film lewat ShowtimeRepository
                showtime = showtime_repo.get(showtime_id)
                if showtime is None:
                    raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")
                if showtime.status != ShowtimeStatus.SCHEDULED:
                    raise ConflictError(
                        f"Jadwal penayangan berstatus {showtime.status.value}, "
                        "tiket tidak dapat dipesan."
                    )
                if showtime.starts_at <= datetime.now(UTC):
                    raise ConflictError("Jadwal penayangan sudah dimulai atau telah lewat.")

                # 3. Validasi kursi fisik studio lewat SeatRepository.get_many
                seats = seat_repo.get_many(valid_seats)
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

                # 4. Pre-check ketersediaan kursi aktif
                active_seats = ticket_repo.get_active_seat_ids(showtime_id, valid_seats)
                if active_seats:
                    raise ConflictError(
                        f"Kursi {sorted(active_seats)} sudah dipesan untuk jadwal ini."
                    )

                # 5. Hitung total dan buat record booking
                total_amount = showtime.base_price * Decimal(len(valid_seats))
                expires_at = datetime.now(UTC) + timedelta(minutes=valid_minutes)

                booking = booking_repo.create(
                    customer_id=customer_id,
                    booking_code=code,
                    total_amount=total_amount,
                    expires_at=expires_at,
                    status=BookingStatus.PENDING,
                )

                # 6. Buat tiket berstatus RESERVED dengan snapshot harga showtime
                seat_prices = [(sid, showtime.base_price) for sid in valid_seats]
                tickets = ticket_repo.batch_create(
                    booking_id=booking.booking_id,
                    showtime_id=showtime_id,
                    seat_prices=seat_prices,
                    status=TicketStatus.RESERVED,
                )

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
        with self._database.transaction() as connection:
            booking = self.repository_type(connection).get(booking_id)
            if booking is None:
                raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")
            tickets = self.ticket_repository_type(connection).list_by_booking(booking_id)
            return BookingWithTickets(booking=booking, tickets=tickets)

    def get_by_code(self, booking_code: str) -> BookingWithTickets:
        """Mencari booking berdasarkan kode unik."""
        code = validate_booking_code(booking_code)
        with self._database.transaction() as connection:
            booking = self.repository_type(connection).get_by_code(code)
            if booking is None:
                raise NotFoundError(f"Booking dengan kode '{code}' tidak ditemukan.")
            tickets = self.ticket_repository_type(connection).list_by_booking(booking.booking_id)
            return BookingWithTickets(booking=booking, tickets=tickets)

    def list_by_customer(
        self, customer_id: int, *, limit: int = 100, offset: int = 0
    ) -> list[Booking]:
        """Mengambil riwayat booking milik seorang pelanggan."""
        with self._database.transaction() as connection:
            return self.repository_type(connection).list_by_customer(
                customer_id, limit=limit, offset=offset
            )

    def list_by_status(
        self, status: BookingStatus | str, *, limit: int = 100, offset: int = 0
    ) -> list[Booking]:
        """Mengambil daftar pemesanan berdasarkan status (PENDING, PAID, CANCELLED, EXPIRED)."""
        valid_status = BookingStatus(status)
        with self._database.transaction() as connection:
            return self.repository_type(connection).list_by_status(
                valid_status, limit=limit, offset=offset
            )

    def cancel_reservation(self, booking_id: int) -> BookingWithTickets:
        """Membatalkan reservasi booking (PENDING) dan membebaskan kursi tiket."""
        with self._database.transaction() as connection:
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
            return BookingWithTickets(booking=updated_booking, tickets=tickets)

    def expire_booking(
        self, booking_id: int, *, reference_time: datetime | None = None
    ) -> BookingWithTickets:
        """Mengakhiri masa berlaku reservasi yang telah melewati batas waktu expires_at."""
        now = reference_time or datetime.now(UTC)
        with self._database.transaction() as connection:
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
            return BookingWithTickets(booking=updated_booking, tickets=tickets)

    def expire_stale_bookings(
        self, *, reference_time: datetime | None = None, limit: int = 100
    ) -> int:
        """Batch cleaner untuk menandai booking PENDING yang telah kadaluarsa menjadi EXPIRED."""
        now = reference_time or datetime.now(UTC)
        expired_count = 0
        with self._database.transaction() as connection:
            booking_repo = self.repository_type(connection)
            ticket_repo = self.ticket_repository_type(connection)

            stale_bookings = booking_repo.list_expired_pending(now, limit=limit)
            for booking in stale_bookings:
                updated = booking_repo.update_status(
                    booking.booking_id,
                    BookingStatus.EXPIRED,
                    expected_status=BookingStatus.PENDING,
                )
                if updated is not None:
                    ticket_repo.update_status_by_booking(booking.booking_id, TicketStatus.EXPIRED)
                    expired_count += 1
        return expired_count

    def validate_payable(
        self, booking_id: int, *, reference_time: datetime | None = None
    ) -> Booking:
        """Memvalidasi apakah booking dapat dibayar (harus PENDING dan belum lewat expires_at)."""
        now = reference_time or datetime.now(UTC)
        with self._database.transaction() as connection:
            booking = self.repository_type(connection).get(booking_id)
            if booking is None:
                raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")
            if booking.status != BookingStatus.PENDING:
                raise ConflictError(
                    f"Booking berstatus {booking.status}, tidak dapat diproses pembayarannya."
                )
            if booking.expires_at <= now:
                raise ConflictError("Masa reservasi booking telah kadaluarsa, pembayaran ditolak.")
            return booking

    @classmethod
    def mark_paid(
        cls,
        connection: Connection,
        booking_id: int,
        *,
        paid_at: datetime | None = None,
    ) -> BookingWithTickets:
        """Kontrak lintas domain untuk modul Payment (Dimas).

        Memperbarui status booking menjadi PAID dan seluruh tiket menjadi ISSUED
        menggunakan koneksi transaksi psycopg yang sama milik modul payment.
        """
        effective_time = paid_at or datetime.now(UTC)
        booking_repo = cls.repository_type(connection)
        ticket_repo = cls.ticket_repository_type(connection)

        booking = booking_repo.get(booking_id)
        if booking is None:
            raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")

        if booking.status == BookingStatus.PAID:
            tickets = ticket_repo.list_by_booking(booking_id)
            return BookingWithTickets(booking=booking, tickets=tickets)

        if booking.status != BookingStatus.PENDING:
            raise ConflictError(
                f"Booking berstatus {booking.status}, tidak dapat diubah menjadi PAID."
            )

        if booking.expires_at <= effective_time:
            raise ConflictError(
                "Masa reservasi booking telah kadaluarsa sebelum pembayaran selesai."
            )

        updated_booking = booking_repo.update_status(
            booking_id, BookingStatus.PAID, expected_status=BookingStatus.PENDING
        )
        if updated_booking is None:
            raise ConflictError("Status booking telah berubah oleh proses lain.")

        ticket_repo.update_status_by_booking(
            booking_id, TicketStatus.ISSUED, issued_at=effective_time
        )
        tickets = ticket_repo.list_by_booking(booking_id)
        return BookingWithTickets(booking=updated_booking, tickets=tickets)

    def confirm_payment(
        self, booking_id: int, *, paid_at: datetime | None = None
    ) -> BookingWithTickets:
        """Standalone helper untuk mengonfirmasi pembayaran dalam transaksi tersendiri."""
        with self._database.transaction() as connection:
            return self.mark_paid(connection, booking_id, paid_at=paid_at)
