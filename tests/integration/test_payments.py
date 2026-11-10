"""Integration test payment terhadap PostgreSQL: sukses, gagal, retry, dan rollback."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from cinema_ticketing.core.enums import BookingStatus, PaymentStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.modules.bookings.service import BookingService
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
