"""Unit test untuk domain booking & ticket (model, validator, dan kalkulasi)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, Mock

import pytest

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.enums import BookingStatus, ShowtimeStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, ValidationError
from cinema_ticketing.modules.bookings import service as booking_module
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets, Ticket
from cinema_ticketing.modules.bookings.repository import BookingRepository
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.bookings.validators import (
    generate_booking_code,
    validate_booking_code,
    validate_expiration_minutes,
    validate_seat_selection,
)

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def make_booking(**overrides) -> Booking:
    data = {
        "booking_id": 1,
        "customer_id": 10,
        "booking_code": "BK-20260101-ABC123",
        "status": BookingStatus.PENDING,
        "total_amount": Decimal("100000.00"),
        "expires_at": NOW + timedelta(minutes=15),
        "created_at": NOW,
    }
    data.update(overrides)
    return Booking(**data)


def make_ticket(ticket_id: int = 1, seat_id: int = 100, **overrides) -> Ticket:
    data = {
        "ticket_id": ticket_id,
        "booking_id": 1,
        "showtime_id": 5,
        "seat_id": seat_id,
        "ticket_price": Decimal("50000.00"),
        "status": TicketStatus.RESERVED,
        "issued_at": None,
        "created_at": NOW,
    }
    data.update(overrides)
    return Ticket(**data)


class TestBookingModels:
    def test_booking_model_fields_and_id_property(self) -> None:
        booking = make_booking()
        assert booking.id == 1
        assert booking.booking_id == 1
        assert booking.customer_id == 10
        assert booking.booking_code == "BK-20260101-ABC123"
        assert booking.status == BookingStatus.PENDING
        assert booking.total_amount == Decimal("100000.00")
        assert booking.created_at == NOW

    def test_booking_status_string_normalization(self) -> None:
        booking = make_booking(status="PAID")
        assert booking.status == BookingStatus.PAID
        assert isinstance(booking.status, BookingStatus)

    def test_ticket_model_fields_and_id_property(self) -> None:
        ticket = make_ticket(ticket_id=42, seat_id=205)
        assert ticket.id == 42
        assert ticket.ticket_id == 42
        assert ticket.seat_id == 205
        assert ticket.status == TicketStatus.RESERVED
        assert ticket.ticket_price == Decimal("50000.00")
        assert ticket.issued_at is None

    def test_ticket_status_string_normalization(self) -> None:
        ticket = make_ticket(status="ISSUED")
        assert ticket.status == TicketStatus.ISSUED
        assert isinstance(ticket.status, TicketStatus)

    def test_booking_with_tickets_aggregate(self) -> None:
        booking = make_booking()
        tickets = [make_ticket(1, 101), make_ticket(2, 102)]
        aggregate = BookingWithTickets(booking=booking, tickets=tickets)
        assert aggregate.id == 1
        assert len(aggregate.tickets) == 2
        assert aggregate.booking.total_amount == Decimal("100000.00")


class TestBookingValidators:
    def test_generate_booking_code_format(self) -> None:
        code1 = generate_booking_code()
        code2 = generate_booking_code()
        assert code1.startswith("BK-")
        assert len(code1) >= 15
        assert code1 != code2
        # Kode hasil generator harus lolos validasi
        assert validate_booking_code(code1) == code1

    @pytest.mark.parametrize(
        "valid_code",
        [
            "BK-123456",
            "BK-20261031-ABCD",
            "CODE_123",
            "TEST-BOOKING-01",
        ],
    )
    def test_validate_booking_code_valid(self, valid_code: str) -> None:
        assert validate_booking_code(valid_code) == valid_code.upper()

    @pytest.mark.parametrize(
        "invalid_code",
        [
            "",
            "   ",
            "AB",  # terlalu pendek (< 4 char)
            "BK@123",  # karakter ilegal @
            "BK#123",  # karakter ilegal #
            "A" * 35,  # terlalu panjang (> 32 char)
        ],
    )
    def test_validate_booking_code_invalid(self, invalid_code: str) -> None:
        with pytest.raises(ValidationError):
            validate_booking_code(invalid_code)

    def test_validate_booking_code_non_string(self) -> None:
        with pytest.raises(ValidationError):
            validate_booking_code(12345)  # type: ignore

    def test_validate_seat_selection_valid(self) -> None:
        seats = validate_seat_selection([1, 2, 3])
        assert seats == [1, 2, 3]

    def test_validate_seat_selection_empty(self) -> None:
        with pytest.raises(ValidationError, match="tidak boleh kosong"):
            validate_seat_selection([])

    def test_validate_seat_selection_duplicates(self) -> None:
        with pytest.raises(ValidationError, match="duplikat"):
            validate_seat_selection([1, 2, 1])

    @pytest.mark.parametrize("invalid_id", [0, -5, "1", None, True, False])
    def test_validate_seat_selection_invalid_ids(self, invalid_id) -> None:
        with pytest.raises(ValidationError):
            validate_seat_selection([invalid_id])  # type: ignore

    def test_validate_seat_selection_exceeds_quota(self) -> None:
        with pytest.raises(ValidationError, match="Maksimal pemesanan"):
            validate_seat_selection(list(range(1, 15)), max_seats=10)

    @pytest.mark.parametrize("valid_min", [1, 15, 30, 60])
    def test_validate_expiration_minutes_valid(self, valid_min: int) -> None:
        assert validate_expiration_minutes(valid_min) == valid_min

    @pytest.mark.parametrize("invalid_min", [0, -1, 61, 100, "15", None, True])
    def test_validate_expiration_minutes_invalid(self, invalid_min) -> None:
        with pytest.raises(ValidationError):
            validate_expiration_minutes(invalid_min)  # type: ignore


class TestBookingServiceAndRepositoryStatusQuery:
    def test_booking_repository_list_by_status_query(self) -> None:
        conn = Mock()
        repo = BookingRepository(conn)
        repo._fetch_all = Mock(return_value=[])

        repo.list_by_status(BookingStatus.PENDING, limit=25, offset=50)
        assert repo._fetch_all.called
        query, params = repo._fetch_all.call_args[0]
        assert "WHERE status = %s" in query
        assert params == (BookingStatus.PENDING.value, 25, 50)

    def test_booking_service_list_by_status_dispatches_to_repository(self) -> None:
        db = MagicMock()
        conn = Mock()
        db.transaction.return_value.__enter__.return_value = conn
        service = BookingService(db)

        mock_repo = Mock()
        dummy = make_booking(status=BookingStatus.PAID)
        mock_repo.list_by_status.return_value = [dummy]
        service.repository_type = Mock(return_value=mock_repo)

        results = service.list_by_status(BookingStatus.PAID, limit=10, offset=0)
        assert results == [dummy]
        mock_repo.list_by_status.assert_called_with(BookingStatus.PAID, limit=10, offset=0)

        results_str = service.list_by_status("PAID", limit=5, offset=2)
        assert results_str == [dummy]
        mock_repo.list_by_status.assert_called_with(BookingStatus.PAID, limit=5, offset=2)


@pytest.fixture
def reservation_service(monkeypatch, transaction_db):
    database, connection = transaction_db
    service = BookingService(database)
    bookings, tickets, customers, showtimes, seats = Mock(), Mock(), Mock(), Mock(), Mock()
    service.repository_type = Mock(return_value=bookings)
    service.ticket_repository_type = Mock(return_value=tickets)
    monkeypatch.setattr(booking_module, "CustomerRepository", Mock(return_value=customers))
    monkeypatch.setattr(booking_module, "ShowtimeRepository", Mock(return_value=showtimes))
    monkeypatch.setattr(booking_module, "SeatRepository", Mock(return_value=seats))
    monkeypatch.setattr(booking_module, "require_active_studio", Mock())
    showtime = Mock(
        id=5,
        studio_id=2,
        status=ShowtimeStatus.SCHEDULED,
        starts_at=datetime.now(UTC) + timedelta(minutes=5),
        base_price=Decimal("50000.00"),
    )
    showtimes.get.return_value = showtimes.get_for_reservation.return_value = showtime
    customers.get_for_share.return_value = Mock(is_active=True)
    seats.get_many.return_value = [Mock(seat_id=100, studio_id=2, is_active=True)]
    tickets.get_active_seat_ids.return_value = []
    bookings.create.side_effect = make_booking
    tickets.batch_create.return_value = [make_ticket()]
    return service, database, connection, bookings, tickets, customers, showtime


@pytest.mark.parametrize("customer_id", [None, 10])
def test_reservation_prices_tickets_and_expires_at_showtime(reservation_service, customer_id):
    service, database, connection, bookings, tickets, customers, showtime = reservation_service
    result = service.create_reservation(
        customer_id, 5, [100], expires_in_minutes=15, expected_total=Decimal("50000.00")
    )

    database.transaction.assert_called_once_with(Permission.BOOKING_WRITE)
    if customer_id is None:
        customers.get_for_share.assert_not_called()
    else:
        customers.get_for_share.assert_called_once_with(customer_id)
    assert result.booking.customer_id == customer_id
    assert result.booking.status == BookingStatus.PENDING
    assert result.booking.total_amount == Decimal("50000.00")
    assert result.booking.expires_at == showtime.starts_at
    tickets.batch_create.assert_called_once_with(
        booking_id=result.booking.id,
        showtime_id=5,
        seat_prices=[(100, Decimal("50000.00"))],
        status=TicketStatus.RESERVED,
    )
    assert result.tickets == tickets.batch_create.return_value
    assert connection.execute.call_args.args[1] == ("booking.create", result.booking.id)
    bookings.expire_pending.assert_called_once()


def test_reservation_rejects_price_change_before_writing(reservation_service):
    service, _, _, bookings, tickets, _, _ = reservation_service
    with pytest.raises(ConflictError, match="Harga berubah"):
        service.create_reservation(None, 5, [100], expected_total=Decimal("45000.00"))
    bookings.create.assert_not_called()
    tickets.batch_create.assert_not_called()


def test_reservation_rejects_inactive_customer(reservation_service):
    service, _, _, bookings, tickets, customers, _ = reservation_service
    customers.get_for_share.return_value.is_active = False
    with pytest.raises(ConflictError, match="nonaktif"):
        service.create_reservation(10, 5, [100])
    bookings.create.assert_not_called()
    tickets.batch_create.assert_not_called()


def test_reservation_rejects_taken_seat(reservation_service):
    service, _, _, bookings, tickets, _, _ = reservation_service
    tickets.get_active_seat_ids.return_value = [100]
    with pytest.raises(ConflictError, match="sudah dipesan"):
        service.create_reservation(None, 5, [100])
    bookings.create.assert_not_called()
    tickets.batch_create.assert_not_called()


@pytest.mark.parametrize(
    ("booking_status", "ticket_status", "permission"),
    [
        (BookingStatus.CANCELLED, TicketStatus.CANCELLED, Permission.BOOKING_WRITE),
        (BookingStatus.EXPIRED, TicketStatus.EXPIRED, Permission.BOOKING_EXPIRE),
    ],
)
def test_ending_reservation_releases_tickets_once(
    reservation_service,
    booking_status,
    ticket_status,
    permission,
):
    service, database, _, bookings, tickets, _, _ = reservation_service
    pending = make_booking(expires_at=NOW)
    ended = replace(pending, status=booking_status)
    bookings.get.side_effect = [pending, ended]
    bookings.update_status.return_value = ended
    tickets.list_by_booking.return_value = [make_ticket(status=ticket_status)]
    if booking_status == BookingStatus.EXPIRED:
        result = service.expire_booking(1, reference_time=NOW)
        repeated = service.expire_booking(1, reference_time=NOW)
    else:
        result = service.cancel_reservation(1)
        repeated = service.cancel_reservation(1)

    assert result.booking == ended
    assert result.tickets == tickets.list_by_booking.return_value
    assert repeated == result
    assert database.transaction.call_args.args == (permission,)
    bookings.update_status.assert_called_once_with(
        1, booking_status, expected_status=BookingStatus.PENDING
    )
    tickets.update_status_by_booking.assert_called_once_with(1, ticket_status)
