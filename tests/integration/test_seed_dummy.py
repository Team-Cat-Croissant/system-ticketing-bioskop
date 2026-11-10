"""Dataset dummy harus konsisten, idempotent, dan tidak menimpa data pengguna."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from psycopg.errors import UniqueViolation

from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.reports.service import ReportService
from scripts.seed_dummy import seed_dummy

pytestmark = pytest.mark.integration

EXPECTED = {
    "customers": 8,
    "profile": 6,
    "cinemas": 2,
    "studios": 4,
    "seats": 96,
    "movies": 4,
    "showtimes": 12,
    "bookings": 12,
    "tickets": 24,
    "payments": 5,
}


def test_dummy_relations_prices_and_statuses_are_consistent(database):
    assert seed_dummy(database) == EXPECTED
    with database.transaction() as connection:
        rows = connection.execute("""
            SELECT b.booking_id, b.status, b.total_amount, sum(t.ticket_price),
                   count(DISTINCT t.showtime_id), array_agg(DISTINCT t.status)
            FROM bookings b JOIN tickets t USING (booking_id)
            WHERE b.booking_code LIKE 'DUMMY-BK-%'
            GROUP BY b.booking_id
        """).fetchall()
        assert len(rows) == 12
        for _, status, total, ticket_total, showtime_count, ticket_statuses in rows:
            expected_ticket_status = {"PENDING": "RESERVED", "PAID": "ISSUED"}.get(status, status)
            assert total == ticket_total
            assert showtime_count == 1
            assert ticket_statuses == [expected_ticket_status]
        assert (
            connection.execute("""
            SELECT count(*) FROM tickets t JOIN bookings b USING (booking_id)
            JOIN seats s USING (seat_id) JOIN showtimes sh USING (showtime_id)
            WHERE b.booking_code LIKE 'DUMMY-BK-%'
              AND (s.studio_id <> sh.studio_id OR NOT s.is_active)
        """).fetchone()[0]
            == 0
        )
        assert (
            connection.execute("""
            SELECT count(*) FROM bookings b JOIN tickets t USING (booking_id)
            JOIN showtimes sh USING (showtime_id)
            WHERE b.booking_code LIKE 'DUMMY-BK-%' AND b.status = 'PENDING'
              AND (b.expires_at <= CURRENT_TIMESTAMP OR sh.starts_at <= CURRENT_TIMESTAMP)
        """).fetchone()[0]
            == 0
        )
        assert (
            connection.execute("""
            SELECT count(*) FROM seats s JOIN studios st USING (studio_id)
            JOIN cinemas c USING (cinema_id) WHERE c.name LIKE '[DUMMY] %' AND NOT s.is_active
        """).fetchone()[0]
            == 4
        )
        payments = connection.execute("""
            SELECT b.status, p.status, p.amount, b.total_amount, p.paid_at,
                   count(t.ticket_id), array_agg(DISTINCT t.status),
                   bool_and(t.issued_at IS NOT NULL)
            FROM bookings b
            JOIN payments p USING (booking_id)
            JOIN tickets t USING (booking_id)
            WHERE b.booking_code LIKE 'DUMMY-BK-%'
            GROUP BY b.booking_id, b.status, p.status, p.amount, b.total_amount, p.paid_at
        """).fetchall()
        assert len(payments) == 5
        for (
            booking_status,
            payment_status,
            amount,
            total,
            paid_at,
            tickets,
            ticket_statuses,
            all_issued,
        ) in payments:
            assert amount == total
            assert tickets == 2
            if payment_status == "SUCCESS":
                assert booking_status == "PAID"
                assert paid_at is not None
                assert ticket_statuses == ["ISSUED"]
                assert all_issued
            else:
                assert payment_status == "FAILED"
                assert booking_status == "PENDING"
                assert paid_at is None
                assert ticket_statuses == ["RESERVED"]
                assert not all_issued

    now = datetime.now(UTC)
    reports = ReportService(database)
    start, end = now - timedelta(days=7), now + timedelta(days=7)
    revenue = reports.revenue_by_day(start, end)
    assert sum(row.payment_count for row in revenue) == 4
    assert sum(row.revenue for row in revenue) == Decimal("460000.00")
    ratio = reports.payment_success_ratio(start, end)
    assert (ratio.total_attempts, ratio.success_count, ratio.failed_count) == (5, 4, 1)
    assert ratio.success_ratio == Decimal("0.8000")
    movies = reports.tickets_per_movie(start, end)
    assert sum(row.paid_tickets for row in movies) == 8
    assert sum(row.revenue for row in movies) == Decimal("460000.00")
    occupancy = reports.occupancy_by_showtime(start, end)
    assert sum(row.sold_tickets for row in occupancy) == 8


def test_dummy_rerun_preserves_ids_user_changes_and_unrelated_data(database):
    token = uuid4().hex
    with database.transaction() as connection:
        real_id = connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (token, f"{token}@example.com"),
        ).fetchone()[0]
    seed_dummy(database)
    with database.transaction() as connection:
        booking_ids = connection.execute(
            "SELECT booking_id FROM bookings WHERE booking_code LIKE 'DUMMY-BK-%' "
            "ORDER BY booking_id"
        ).fetchall()
        booking_id = connection.execute(
            "SELECT booking_id FROM bookings WHERE booking_code = 'DUMMY-BK-001'"
        ).fetchone()[0]
        connection.execute("UPDATE customers SET phone = NULL WHERE username = 'dummy_alya'")
    BookingService(database).cancel_reservation(booking_id)
    assert seed_dummy(database) == EXPECTED
    with database.transaction() as connection:
        assert (
            connection.execute(
                "SELECT booking_id FROM bookings WHERE booking_code LIKE 'DUMMY-BK-%' "
                "ORDER BY booking_id"
            ).fetchall()
            == booking_ids
        )
        assert (
            connection.execute(
                "SELECT status FROM bookings WHERE booking_id = %s", (booking_id,)
            ).fetchone()[0]
            == "CANCELLED"
        )
        assert connection.execute(
            "SELECT DISTINCT status FROM tickets WHERE booking_id = %s", (booking_id,)
        ).fetchall() == [("CANCELLED",)]
        assert (
            connection.execute(
                "SELECT phone FROM customers WHERE username = 'dummy_alya'"
            ).fetchone()[0]
            is None
        )
        assert (
            connection.execute(
                "SELECT username FROM customers WHERE customer_id = %s", (real_id,)
            ).fetchone()[0]
            == token
        )


def test_dummy_conflict_rolls_back_all_inserts(database):
    with database.transaction() as connection:
        connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s)",
            ("dummy_bima", f"{uuid4().hex}@example.com"),
        )
    with pytest.raises(UniqueViolation):
        seed_dummy(database)
    with database.transaction() as connection:
        assert (
            connection.execute(
                "SELECT count(*) FROM customers WHERE username = 'dummy_alya'"
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute(
                "SELECT count(*) FROM profile p JOIN customers c USING (customer_id) "
                "WHERE c.username = 'dummy_alya'"
            ).fetchone()[0]
            == 0
        )
