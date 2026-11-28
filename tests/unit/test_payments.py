"""Unit test domain payment: model, validator, dan helper simulasi."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.enums import BookingStatus, PaymentStatus, ShowtimeStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, ValidationError
from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.payments.models import Payment, PaymentResult
from cinema_ticketing.modules.payments.service import PaymentService
from cinema_ticketing.modules.payments.validators import (
    generate_payment_reference,
    validate_payment_amount,
    validate_payment_method,
    validate_payment_reference,
)

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def make_payment(**overrides) -> Payment:
    data = {
        "payment_id": 1,
        "booking_id": 10,
        "provider_reference": "PAY-TEST-1",
        "payment_method": "CARD",
        "amount": Decimal("100000.00"),
        "status": PaymentStatus.SUCCESS,
        "paid_at": NOW,
        "created_at": NOW,
    }
    data.update(overrides)
    return Payment(**data)


def test_payment_model_fields_and_status_normalization() -> None:
    payment = make_payment(status="FAILED", paid_at=None)
    assert payment.id == 1
    assert payment.booking_id == 10
    assert payment.status == PaymentStatus.FAILED
    assert isinstance(payment.status, PaymentStatus)
    assert payment.amount == Decimal("100000.00")
    assert payment.paid_at is None


def test_payment_result_exposes_success_flag() -> None:
    booking = Booking(
        booking_id=10,
        customer_id=1,
        booking_code="BK-20260101-ABC",
        status=BookingStatus.PAID,
        total_amount=Decimal("100000.00"),
        expires_at=NOW,
        created_at=NOW,
    )
    ticket = Ticket(
        ticket_id=1,
        booking_id=10,
        showtime_id=2,
        seat_id=3,
        ticket_price=Decimal("100000.00"),
        status=TicketStatus.ISSUED,
        issued_at=NOW,
        created_at=NOW,
    )
    result = PaymentResult(payment=make_payment(), booking=booking, tickets=[ticket])
    assert result.id == 1
    assert result.is_successful is True
    assert result.tickets == [ticket]


@pytest.mark.parametrize("value", ["100000", 100000, Decimal("100000.00"), "0.01"])
def test_validate_payment_amount_valid(value) -> None:
    assert validate_payment_amount(value) == Decimal(str(value)).quantize(Decimal("0.01"))


@pytest.mark.parametrize(
    "value",
    [0, -1, "0", "-500", None, True, "abc", Decimal("NaN"), Decimal("Infinity")],
)
def test_validate_payment_amount_invalid(value) -> None:
    with pytest.raises(ValidationError):
        validate_payment_amount(value)


def test_validate_payment_amount_rejects_more_than_two_decimals() -> None:
    with pytest.raises(ValidationError, match="dua angka desimal"):
        validate_payment_amount("1000.001")


def test_validate_payment_amount_rejects_excess_scale() -> None:
    with pytest.raises(ValidationError, match="NUMERIC"):
        validate_payment_amount("10000000000.00")


@pytest.mark.parametrize("value", ["card", " CARD ", "e-wallet", "bank_transfer", "QRIS2"])
def test_validate_payment_method_valid(value) -> None:
    assert validate_payment_method(value) in {"CARD", "E-WALLET", "BANK_TRANSFER", "QRIS2"}


@pytest.mark.parametrize("value", ["", "   ", "CARD PAY", "CARD@PAY", "A" * 25, None, 123])
def test_validate_payment_method_invalid(value) -> None:
    with pytest.raises(ValidationError):
        validate_payment_method(value)


def test_validate_payment_reference_generates_when_missing() -> None:
    reference = validate_payment_reference(None)
    assert reference.startswith("PAY-")
    assert len(reference) <= 100
    assert reference != validate_payment_reference(None)


@pytest.mark.parametrize("value", ["REF-123", "provider/reference-1", "X" * 100])
def test_validate_payment_reference_valid(value) -> None:
    assert validate_payment_reference(value) == value


@pytest.mark.parametrize("value", ["", "   ", "REF 123", "X" * 101, 123])
def test_validate_payment_reference_invalid(value) -> None:
    with pytest.raises(ValidationError):
        validate_payment_reference(value)


def test_generate_payment_reference_is_unique_and_bounded() -> None:
    first = generate_payment_reference()
    second = generate_payment_reference()
    assert first != second
    assert first.startswith("PAY-")
    assert len(first) <= 100


@pytest.fixture
def payment_service(transaction_db, monkeypatch):
    database, connection = transaction_db
    now = datetime.now(UTC)
    booking = Booking(
        booking_id=10,
        customer_id=None,
        booking_code="BK-TEST",
        status=BookingStatus.PENDING,
        total_amount=Decimal("100000.00"),
        expires_at=now + timedelta(minutes=15),
        created_at=now - timedelta(minutes=1),
    )
    showtime = Mock(status=ShowtimeStatus.SCHEDULED, starts_at=now + timedelta(hours=1))
    service = PaymentService(database)
    payments, bookings, tickets = Mock(), Mock(), Mock()
    payments.get_success_by_booking.return_value = None
    payments.create.side_effect = make_payment
    service.repository_type = Mock(return_value=payments)
    monkeypatch.setattr(BookingService, "repository_type", Mock(return_value=bookings))
    monkeypatch.setattr(BookingService, "ticket_repository_type", Mock(return_value=tickets))
    monkeypatch.setattr(BookingService, "_lock_for_payment", Mock(return_value=(booking, showtime)))
    return service, database, connection, payments, bookings, tickets, booking


def test_failed_payment_can_retry_then_only_success_issues_tickets(payment_service):
    service, database, connection, payments, bookings, tickets, booking = payment_service
    issued_at = datetime.now(UTC)
    paid = replace(booking, status=BookingStatus.PAID)
    issued = Ticket(
        ticket_id=1,
        booking_id=10,
        showtime_id=2,
        seat_id=3,
        ticket_price=booking.total_amount,
        status=TicketStatus.ISSUED,
        issued_at=issued_at,
        created_at=booking.created_at,
    )
    bookings.mark_paid.return_value = paid
    tickets.list_by_booking.return_value = [issued]

    failure = service.process_payment(10, "100000", "CASH", simulate_success=False)
    assert failure.payment.status == PaymentStatus.FAILED
    assert failure.payment.paid_at is None
    assert failure.booking == booking
    assert failure.tickets == []
    bookings.mark_paid.assert_not_called()
    tickets.update_status_by_booking.assert_not_called()

    success = service.process_payment(10, "100000", "CASH", paid_at=issued_at)
    assert success.payment.status == PaymentStatus.SUCCESS
    assert success.payment.paid_at == issued_at
    assert success.booking == paid
    assert success.tickets == [issued]
    assert database.transaction.call_args.args == (Permission.PAYMENT,)
    bookings.mark_paid.assert_called_once_with(10)
    tickets.update_status_by_booking.assert_called_once_with(
        10,
        TicketStatus.ISSUED,
        issued_at=issued_at,
    )
    assert connection.execute.call_args.args[1] == ("ticket.issue", 10)

    payments.get_success_by_booking.return_value = success.payment
    with pytest.raises(ConflictError, match="pembayaran ulang ditolak"):
        service.process_payment(10, "100000", "CASH")
    assert payments.create.call_count == 2


@pytest.mark.parametrize(
    ("amount", "updated_status", "exception"),
    [
        ("90000", BookingStatus.PENDING, ValidationError),
        ("100000", BookingStatus.EXPIRED, ConflictError),
    ],
)
def test_payment_rejects_unpayable_booking_without_writing(
    payment_service,
    amount,
    updated_status,
    exception,
):
    service, _, _, payments, bookings, tickets, booking = payment_service
    _, showtime = BookingService._lock_for_payment.return_value
    BookingService._lock_for_payment.return_value = (
        replace(booking, status=updated_status),
        showtime,
    )
    with pytest.raises(exception):
        service.process_payment(10, amount, "CASH")
    payments.create.assert_not_called()
    bookings.mark_paid.assert_not_called()
    tickets.update_status_by_booking.assert_not_called()
