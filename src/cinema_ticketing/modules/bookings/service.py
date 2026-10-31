"""Layanan domain booking dan ticket: validasi, reservasi atomik, pembatalan, dan expiry."""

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
from cinema_ticketing.shared.service import ReadService


class TicketService(ReadService[Ticket]):
    repository_type = TicketRepository

    def list_by_booking(self, booking_id: int) -> list[Ticket]:
        with self._database.transaction() as connection:
            return self.repository_type(connection).list_by_booking(booking_id)

    def list_by_showtime(self, showtime_id: int) -> list[Ticket]:
        with self._database.transaction() as connection:
            return self.repository_type(connection).list_by_showtime(showtime_id)


class BookingService(ReadService[Booking]):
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
        code = validate_booking_code(booking_code) if booking_code is not None else generate_booking_code()

        try:
            with self._database.transaction() as connection:
                # 1. Validasi keberadaan dan keaktifan pelanggan
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT customer_id, is_active FROM customers WHERE customer_id = %s",
                        (customer_id,),
                    )
                    customer_row = cursor.fetchone()
                    if customer_row is None:
                        raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
                    if not customer_row[1]:
                        raise ConflictError(f"Pelanggan dengan ID {customer_id} sedang nonaktif.")

                    # 2. Validasi jadwal penayangan film
                    cursor.execute(
                        """
                        SELECT showtime_id, studio_id, starts_at, base_price, status
                        FROM showtimes
                        WHERE showtime_id = %s
                        """,
                        (showtime_id,),
                    )
                    showtime_row = cursor.fetchone()
                    if showtime_row is None:
                        raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")

                    _, studio_id, starts_at, base_price, st_status = showtime_row
                    if ShowtimeStatus(st_status) != ShowtimeStatus.SCHEDULED:
                        raise ConflictError(
                            f"Jadwal penayangan berstatus {st_status}, tiket tidak dapat dipesan."
                        )
                    if starts_at <= datetime.now(UTC):
                        raise ConflictError("Jadwal penayangan sudah dimulai atau telah lewat.")

                    # 3. Validasi kursi fisik studio
                    cursor.execute(
                        """
                        SELECT seat_id, studio_id, is_active
                        FROM seats
                        WHERE seat_id = ANY(%s)
                        """,
                        (valid_seats,),
                    )
                    seats_found = cursor.fetchall()
                    seat_map = {row[0]: (row[1], row[2]) for row in seats_found}

                    for sid in valid_seats:
                        if sid not in seat_map:
                            raise NotFoundError(f"Kursi dengan ID {sid} tidak ditemukan.")
                        seat_studio_id, seat_is_active = seat_map[sid]
                        if not seat_is_active:
                            raise ConflictError(f"Kursi ID {sid} sedang nonaktif.")
                        if seat_studio_id != studio_id:
                            raise ConflictError(
                                f"Kursi ID {sid} berada di studio ID {seat_studio_id}, "
                                f"bukan studio jadwal ({studio_id})."
                            )

                booking_repo = self.repository_type(connection)
                ticket_repo = self.ticket_repository_type(connection)

                # 4. Pre-check ketersediaan kursi aktif
                active_seats = ticket_repo.get_active_seat_ids(showtime_id, valid_seats)
                if active_seats:
                    raise ConflictError(
                        f"Kursi {sorted(active_seats)} sudah dipesan untuk jadwal ini."
                    )

                # 5. Hitung total dan buat record booking
                total_amount = base_price * Decimal(len(valid_seats))
                expires_at = datetime.now(UTC) + timedelta(minutes=valid_minutes)

                booking = booking_repo.create(
                    customer_id=customer_id,
                    booking_code=code,
                    total_amount=total_amount,
                    expires_at=expires_at,
                    status=BookingStatus.PENDING,
                )

                # 6. Buat tiket berstatus RESERVED dengan snapshot harga showtime
                seat_prices = [(sid, base_price) for sid in valid_seats]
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
                raise ConflictError("Salah satu atau lebih kursi yang dipilih telah dipesan pengguna lain.") from exc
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
