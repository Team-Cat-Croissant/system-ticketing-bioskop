"""Integration test payment terhadap PostgreSQL: sukses, gagal, retry, dan rollback."""

import concurrent.futures
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from psycopg.errors import CheckViolation

from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.enums import BookingStatus, PaymentStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.cinemas.service import CinemaService, SeatService, StudioService
from cinema_ticketing.modules.customers.service import CustomerService
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService
from cinema_ticketing.modules.payments.service import PaymentService

pytestmark = pytest.mark.integration

MISSING_ID = 999_999


@pytest.fixture
def payment_env(database):
    """Data master dan satu showtime masa depan untuk pengujian payment."""
    now = datetime.now(UTC)
    with database.transaction() as connection:
        customer_id = connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (f"pay_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]
        cinema_id = connection.execute(
            "INSERT INTO cinemas (name, address) VALUES (%s, %s) RETURNING cinema_id",
            ("Payment Cinema", "Jl. Payment"),
        ).fetchone()[0]
        studio_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Studio Payment"),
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
        movie_id = connection.execute(
            "INSERT INTO movies (title, duration_minutes) VALUES (%s, %s) RETURNING movie_id",
            ("Payment Movie", 120),
        ).fetchone()[0]
        showtime_id = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price, status)
            VALUES (%s, %s, %s, %s, %s, 'SCHEDULED') RETURNING showtime_id
            """,
            (
                movie_id,
                studio_id,
                now + timedelta(days=1),
                now + timedelta(days=1, hours=2),
                Decimal("50000.00"),
            ),
        ).fetchone()[0]
        return {
            "customer_id": customer_id,
            "showtime_id": showtime_id,
            "seat_ids": seat_ids,
        }


def reserve(database, env, seat_count=2, start=0):
    booking = BookingService(database).create_reservation(
        env["customer_id"], env["showtime_id"], env["seat_ids"][start : start + seat_count]
    )
    return booking.booking.booking_id


def test_successful_payment_updates_payment_booking_and_tickets(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 2)
    service = PaymentService(database)

    result = service.process_payment(booking_id, Decimal("100000.00"), "card")

    assert result.payment.status == PaymentStatus.SUCCESS
    assert result.payment.payment_method == "CARD"
    assert result.payment.amount == Decimal("100000.00")
    assert result.payment.paid_at is not None
    assert result.payment.provider_reference.startswith("PAY-")
    assert result.booking.status == BookingStatus.PAID
    assert len(result.tickets) == 2
    assert {ticket.status for ticket in result.tickets} == {TicketStatus.ISSUED}
    assert {ticket.issued_at for ticket in result.tickets} == {result.payment.paid_at}

    saved = service.get(result.payment.payment_id)
    assert saved == result.payment
    detail = BookingService(database).get_detail(booking_id)
    assert detail.booking.status == BookingStatus.PAID


def test_failed_payment_keeps_booking_pending(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 2)
    service = PaymentService(database)

    result = service.process_payment(booking_id, "100000", "CARD", simulate_success=False)

    assert result.payment.status == PaymentStatus.FAILED
    assert result.payment.paid_at is None
    assert result.booking.status == BookingStatus.PENDING
    assert result.tickets == []
    detail = BookingService(database).get_detail(booking_id)
    assert detail.booking.status == BookingStatus.PENDING
    assert {ticket.status for ticket in detail.tickets} == {TicketStatus.RESERVED}


def test_retry_after_failed_payment_records_history(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 1)
    service = PaymentService(database)

    service.process_payment(booking_id, "50000", "EWALLET", simulate_success=False)
    success = service.process_payment(booking_id, "50000", "EWALLET")

    history = service.list_by_booking(booking_id)
    assert len(history) == 2
    assert [payment.status for payment in history] == [
        PaymentStatus.SUCCESS,
        PaymentStatus.FAILED,
    ]
    assert history[0].payment_id == success.payment.payment_id
    assert BookingService(database).get(booking_id).status == BookingStatus.PAID


def test_amount_mismatch_is_rejected_without_recording(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 2)
    service = PaymentService(database)

    with pytest.raises(ValidationError, match="total booking"):
        service.process_payment(booking_id, "50000", "CARD")

    assert service.list_by_booking(booking_id) == []
    assert BookingService(database).get(booking_id).status == BookingStatus.PENDING


def test_payment_amount_trigger_rejects_direct_insert(database, payment_env) -> None:
    """Trigger DB tetap menjaga nominal walau INSERT tidak lewat PaymentService."""
    booking_id = reserve(database, payment_env, 2)

    with pytest.raises(CheckViolation, match="amount must equal booking total"):
        with database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO payments (
                    booking_id, provider_reference, payment_method, amount, status
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    booking_id,
                    f"REF-TRIGGER-{uuid4().hex[:12].upper()}",
                    "CARD",
                    Decimal("50000.00"),
                    PaymentStatus.SUCCESS.value,
                ),
            )

    assert PaymentService(database).list_by_booking(booking_id) == []
    assert BookingService(database).get(booking_id).status == BookingStatus.PENDING


def test_expired_booking_cannot_be_paid(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 1)
    with database.transaction() as connection:
        connection.execute(
            "UPDATE bookings SET expires_at = NOW() - INTERVAL '1 minute' WHERE booking_id = %s",
            (booking_id,),
        )
    service = PaymentService(database)

    with pytest.raises(ConflictError, match="kadaluarsa"):
        service.process_payment(booking_id, "50000", "CARD")

    assert service.list_by_booking(booking_id) == []
    assert BookingService(database).get(booking_id).status == BookingStatus.PENDING


def test_cancelled_booking_cannot_be_paid(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 1)
    BookingService(database).cancel_reservation(booking_id)
    service = PaymentService(database)

    with pytest.raises(ConflictError, match="CANCELLED"):
        service.process_payment(booking_id, "50000", "CARD")

    assert service.list_by_booking(booking_id) == []


def test_booking_can_only_have_one_successful_payment(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 1)
    service = PaymentService(database)
    service.process_payment(booking_id, "50000", "CARD")

    with pytest.raises(ConflictError, match="SUCCESS"):
        service.process_payment(booking_id, "50000", "CARD", provider_reference="REF-2")

    assert len(service.list_by_booking(booking_id)) == 1


def test_duplicate_provider_reference_is_rejected(database, payment_env) -> None:
    booking_id = reserve(database, payment_env, 1)
    service = PaymentService(database)
    service.process_payment(
        booking_id, "50000", "CARD", provider_reference="REF-DUP", simulate_success=False
    )

    with pytest.raises(ConflictError, match="sudah pernah digunakan"):
        service.process_payment(
            booking_id, "50000", "CARD", provider_reference="REF-DUP", simulate_success=False
        )

    assert len(service.list_by_booking(booking_id)) == 1


def test_payment_rolls_back_when_booking_update_fails(database, payment_env, monkeypatch) -> None:
    booking_id = reserve(database, payment_env, 1)
    service = PaymentService(database)

    def fail_mark_paid(cls, connection, target_id, *, paid_at=None):
        raise RuntimeError("simulasi kegagalan update booking/tiket")

    monkeypatch.setattr(BookingService, "mark_paid", classmethod(fail_mark_paid))

    with pytest.raises(RuntimeError, match="simulasi kegagalan"):
        service.process_payment(booking_id, "50000", "CARD")

    assert service.list_by_booking(booking_id) == []
    assert BookingService(database).get(booking_id).status == BookingStatus.PENDING


def test_missing_booking_errors(database, payment_env) -> None:
    service = PaymentService(database)
    with pytest.raises(NotFoundError):
        service.process_payment(MISSING_ID, "50000", "CARD")
    with pytest.raises(NotFoundError):
        service.list_by_booking(MISSING_ID)
    with pytest.raises(NotFoundError):
        service.get(MISSING_ID)


def test_payment_list_pagination(database, payment_env) -> None:
    first = reserve(database, payment_env, 1)
    second = reserve(database, payment_env, 1, start=1)
    service = PaymentService(database)
    service.process_payment(first, "50000", "CARD", simulate_success=False)
    service.process_payment(second, "50000", "CARD", simulate_success=False)

    assert len(service.list(limit=1000)) >= 2
    assert len(service.list_by_booking(first, limit=1)) == 1
    assert service.list_by_booking(first, offset=1) == []


def test_concurrent_successful_payments_allow_only_one(database, payment_env) -> None:
    """Dua percobaan SUCCESS bersamaan: tepat satu menang, lainnya ConflictError."""
    db_url = os.getenv("TEST_DATABASE_URL")
    if not db_url:
        pytest.skip("Atur TEST_DATABASE_URL untuk menjalankan concurrency test.")

    real_db = Database(Settings(database_url=db_url))
    token = uuid4().hex[:8]
    customer = CustomerService(real_db).create(f"payconc_{token}", f"{token}@example.com")
    cinema = CinemaService(real_db).create("Payment Conc Cinema", "Jl. Conc")
    studio = StudioService(real_db).create(cinema.cinema_id, "Studio Conc")
    seats = [SeatService(real_db).create_seat(studio.studio_id, "A", number) for number in (1, 2)]
    movie = MovieService(real_db).create("Payment Conc Movie", 100)
    showtime = ShowtimeService(real_db).create(
        movie.movie_id,
        studio.studio_id,
        datetime.now(UTC) + timedelta(days=1),
        Decimal("50000.00"),
    )
    booking = BookingService(real_db).create_reservation(
        customer.customer_id, showtime.showtime_id, [seat.seat_id for seat in seats]
    )
    booking_id = booking.booking.booking_id

    service = PaymentService(real_db)
    successes = []
    conflicts = []

    def pay(reference: str) -> None:
        try:
            successes.append(
                service.process_payment(booking_id, "100000", "CARD", provider_reference=reference)
            )
        except ConflictError as exc:
            conflicts.append(str(exc))

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(pay, f"REF-CONC-{token}-{index}") for index in range(2)]
            for future in futures:
                future.result()

        assert len(successes) == 1
        assert len(conflicts) == 1
        detail = BookingService(real_db).get_detail(booking_id)
        assert detail.booking.status == BookingStatus.PAID
        assert {ticket.status for ticket in detail.tickets} == {TicketStatus.ISSUED}
        history = service.list_by_booking(booking_id)
        assert len(history) == 1
        assert history[0].status == PaymentStatus.SUCCESS
    finally:
        with real_db.transaction() as connection:
            connection.execute("DELETE FROM payments WHERE booking_id = %s", (booking_id,))
            connection.execute("DELETE FROM tickets WHERE booking_id = %s", (booking_id,))
            connection.execute("DELETE FROM bookings WHERE booking_id = %s", (booking_id,))
            connection.execute(
                "DELETE FROM showtimes WHERE showtime_id = %s", (showtime.showtime_id,)
            )
            connection.execute("DELETE FROM seats WHERE studio_id = %s", (studio.studio_id,))
            connection.execute("DELETE FROM movies WHERE movie_id = %s", (movie.movie_id,))
            connection.execute("DELETE FROM studios WHERE studio_id = %s", (studio.studio_id,))
            connection.execute("DELETE FROM cinemas WHERE cinema_id = %s", (cinema.cinema_id,))
            connection.execute(
                "DELETE FROM customers WHERE customer_id = %s", (customer.customer_id,)
            )
