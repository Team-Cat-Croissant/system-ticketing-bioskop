"""Demo end-to-end booking → payment → report dalam transaksi yang selalu di-rollback."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from psycopg import Connection

from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.cinemas.service import CinemaService, SeatService, StudioService
from cinema_ticketing.modules.customers.service import CustomerService
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService
from cinema_ticketing.modules.payments.service import PaymentService
from cinema_ticketing.modules.reports.service import ReportService


class DemoDatabase(Database):
    """Semua service memakai savepoint pada koneksi demo yang sama."""

    def __init__(self, settings: Settings, connection: Connection) -> None:
        super().__init__(settings)
        self._connection = connection

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        with self._connection.transaction():
            yield self._connection


def demo(database: Database) -> None:
    token = uuid4().hex[:10]
    customer = CustomerService(database).create(f"demo_{token}", f"{token}@example.com")
    cinema = CinemaService(database).create("[DEMO] Cinema Payment", "Jl. Demo")
    studio = StudioService(database).create(cinema.cinema_id, "Studio Demo")
    seats = [
        SeatService(database).create_seat(studio.studio_id, "A", number) for number in (1, 2, 3)
    ]
    movie = MovieService(database).create("[DEMO] Film Payment", 120)
    showtime = ShowtimeService(database).create(
        movie.movie_id,
        studio.studio_id,
        datetime.now(UTC) + timedelta(days=1),
        Decimal("50000.00"),
    )

    bookings = BookingService(database)
    payments = PaymentService(database)
    paid_booking = bookings.create_reservation(
        customer.customer_id, showtime.showtime_id, [seats[0].seat_id, seats[1].seat_id]
    )
    failed_booking = bookings.create_reservation(
        customer.customer_id, showtime.showtime_id, [seats[2].seat_id]
    )
    print(
        "1. Reservasi:",
        paid_booking.booking.booking_code,
        paid_booking.booking.total_amount,
        "dan",
        failed_booking.booking.booking_code,
        failed_booking.booking.total_amount,
    )

    paid = payments.process_payment(
        paid_booking.booking.booking_id, paid_booking.booking.total_amount, "CARD"
    )
    print("2. Payment sukses:", paid.payment.status.value, paid.booking.status.value)

    failed = payments.process_payment(
        failed_booking.booking.booking_id,
        failed_booking.booking.total_amount,
        "EWALLET",
        simulate_success=False,
    )
    print("3. Payment gagal:", failed.payment.status.value, failed.booking.status.value)

    retried = payments.process_payment(
        failed_booking.booking.booking_id, failed_booking.booking.total_amount, "EWALLET"
    )
    print("4. Retry sukses:", retried.payment.status.value, retried.booking.status.value)
    history = payments.list_by_booking(failed_booking.booking.booking_id)
    print("5. Riwayat percobaan:", [payment.status.value for payment in history])

    reports = ReportService(database)
    start = datetime.now(UTC) - timedelta(hours=1)
    end = datetime.now(UTC) + timedelta(days=3)
    print("6. Pendapatan harian:", reports.revenue_by_day(start, end))
    print("7. Tiket per film:", reports.tickets_per_movie(start, end))
    print("8. Okupansi:", reports.occupancy_by_showtime(start, end))
    print("9. Rasio payment:", reports.payment_success_ratio(start, end))


def main() -> None:
    settings = Settings.from_env()
    with Database(settings).transaction() as connection:
        with connection.transaction(force_rollback=True):
            demo(DemoDatabase(settings, connection))
    print("Demo selesai. Seluruh perubahan demo di-rollback; nomor sequence dapat bertambah.")


if __name__ == "__main__":
    main()
