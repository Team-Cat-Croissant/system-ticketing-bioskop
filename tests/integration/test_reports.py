"""Integration test laporan terhadap PostgreSQL: JOIN, subquery, dan agregasi."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.payments.service import PaymentService
from cinema_ticketing.modules.reports.service import ReportService

pytestmark = pytest.mark.integration


@pytest.fixture
def report_env(database):
    """Tiga film, dua jadwal, dan tiga kursi untuk data laporan."""
    now = datetime.now(UTC)
    with database.transaction() as connection:
        customer_id = connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (f"report_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]
        cinema_id = connection.execute(
            "INSERT INTO cinemas (name, address, city) VALUES (%s, %s, %s) RETURNING cinema_id",
            ("Report Cinema", "Jl. Laporan", "Bandung"),
        ).fetchone()[0]
        studio_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Report Studio"),
        ).fetchone()[0]
        seat_ids = [
            connection.execute(
                """
                INSERT INTO seats (studio_id, seat_row, seat_number)
                VALUES (%s, 'A', %s) RETURNING seat_id
                """,
                (studio_id, number),
            ).fetchone()[0]
            for number in (1, 2, 3)
        ]
        movie_ids = [
            connection.execute(
                "INSERT INTO movies (title, duration_minutes) VALUES (%s, %s) RETURNING movie_id",
                (title, 120),
            ).fetchone()[0]
            for title in ("Report Movie 1", "Report Movie 2", "Report Movie 3")
        ]
        showtime_1 = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price, status)
            VALUES (%s, %s, %s, %s, %s, 'SCHEDULED') RETURNING showtime_id
            """,
            (
                movie_ids[0],
                studio_id,
                now + timedelta(days=1),
                now + timedelta(days=1, hours=2),
                Decimal("50000.00"),
            ),
        ).fetchone()[0]
        showtime_2 = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price, status)
            VALUES (%s, %s, %s, %s, %s, 'SCHEDULED') RETURNING showtime_id
            """,
            (
                movie_ids[1],
                studio_id,
                now + timedelta(days=2),
                now + timedelta(days=2, hours=2),
                Decimal("50000.00"),
            ),
        ).fetchone()[0]
        return {
            "customer_id": customer_id,
            "cinema_id": cinema_id,
            "studio_id": studio_id,
            "seat_ids": seat_ids,
            "movie_ids": movie_ids,
            "showtime_1": showtime_1,
            "showtime_2": showtime_2,
        }


@pytest.fixture
def report_data(database, report_env):
    """Dua payment SUCCESS dan satu payment FAILED pada rentang waktu sekarang."""
    bookings = BookingService(database)
    payments = PaymentService(database)

    paid_two = bookings.create_reservation(
        report_env["customer_id"], report_env["showtime_1"], report_env["seat_ids"][:2]
    ).booking.booking_id
    failed_one = bookings.create_reservation(
        report_env["customer_id"], report_env["showtime_1"], report_env["seat_ids"][2:3]
    ).booking.booking_id
    paid_one = bookings.create_reservation(
        report_env["customer_id"], report_env["showtime_2"], report_env["seat_ids"][:1]
    ).booking.booking_id

    payments.process_payment(paid_two, "100000", "CARD")
    payments.process_payment(failed_one, "50000", "CARD", simulate_success=False)
    payments.process_payment(paid_one, "50000", "EWALLET")

    now = datetime.now(UTC)
    return {
        "start": now - timedelta(hours=1),
        "end": now + timedelta(days=3),
        "today": now.replace(hour=0, minute=0, second=0, microsecond=0),
        "movie_ids": report_env["movie_ids"],
        "showtime_1": report_env["showtime_1"],
        "showtime_2": report_env["showtime_2"],
    }


def test_revenue_report_aggregates_successful_payments(database, report_data) -> None:
    rows = ReportService(database).revenue_by_day(report_data["start"], report_data["end"])
    assert len(rows) == 1
    assert rows[0].day == report_data["today"]
    assert rows[0].payment_count == 2
    assert rows[0].revenue == Decimal("150000.00")


def test_ticket_report_includes_movies_without_sales(database, report_data) -> None:
    rows = ReportService(database).tickets_per_movie(report_data["start"], report_data["end"])
    by_movie = {row.movie_id: row for row in rows}
    movie_1, movie_2, movie_3 = report_data["movie_ids"]
    assert len(rows) == 3
    assert by_movie[movie_1].paid_tickets == 2
    assert by_movie[movie_1].revenue == Decimal("100000.00")
    assert by_movie[movie_2].paid_tickets == 1
    assert by_movie[movie_3].paid_tickets == 0  # film tanpa jadwal
    assert by_movie[movie_3].revenue == Decimal("0.00")


def test_occupancy_report_uses_only_issued_tickets(database, report_data) -> None:
    rows = ReportService(database).occupancy_by_showtime(report_data["start"], report_data["end"])
    by_showtime = {row.showtime_id: row for row in rows}
    assert len(rows) == 2

    first = by_showtime[report_data["showtime_1"]]
    assert first.total_seats == 3
    assert first.sold_tickets == 2
    assert first.occupancy_ratio == Decimal("0.6667")

    second = by_showtime[report_data["showtime_2"]]
    assert second.total_seats == 3
    assert second.sold_tickets == 1
    assert second.occupancy_ratio == Decimal("0.3333")


def test_payment_success_ratio_report(database, report_data) -> None:
    report = ReportService(database).payment_success_ratio(report_data["start"], report_data["end"])
    assert report.total_attempts == 3
    assert report.success_count == 2
    assert report.failed_count == 1
    assert report.pending_count == 0
    assert report.success_ratio == Decimal("0.6667")


def test_reports_respect_time_range(database, report_data) -> None:
    service = ReportService(database)
    future_start = report_data["end"] + timedelta(days=10)
    future_end = future_start + timedelta(days=1)

    assert service.revenue_by_day(future_start, future_end) == []
    assert service.occupancy_by_showtime(future_start, future_end) == []
    ratio = service.payment_success_ratio(future_start, future_end)
    assert ratio.total_attempts == 0
    assert ratio.success_ratio == Decimal("0")
    movies = service.tickets_per_movie(future_start, future_end)
    assert {row.paid_tickets for row in movies} == {0}


def test_invalid_report_range_is_rejected(database) -> None:
    now = datetime.now(UTC)
    with pytest.raises(ValidationError):
        ReportService(database).revenue_by_day(now, now)
    with pytest.raises(ValidationError):
        ReportService(database).payment_success_ratio(now, now - timedelta(days=1))
