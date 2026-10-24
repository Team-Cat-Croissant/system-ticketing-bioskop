from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from cinema_ticketing.core.enums import TicketStatus
from cinema_ticketing.core.exceptions import ConflictError
from cinema_ticketing.database.models import (
    Booking,
    Cinema,
    Customer,
    Movie,
    Profile,
    Seat,
    Showtime,
    Studio,
    Ticket,
)
from cinema_ticketing.modules.customers.service import CustomerService

pytestmark = pytest.mark.integration


def test_customer_service_persists_and_rejects_duplicate_email(database) -> None:
    service = CustomerService(database)
    email = f"{uuid4().hex}@example.com"
    customer = service.create(" Demo ", f" {email.upper()} ", "+62 812-3456-7890")
    assert customer.id is not None
    saved = service.get(customer.id)
    assert (saved.name, saved.email, saved.phone) == ("Demo", email, "+6281234567890")
    with pytest.raises(ConflictError):
        service.create("Other", email)
    assert service.get(customer.id).name == "Demo"


def test_transaction_rolls_back_customer_and_profile(database) -> None:
    email = f"{uuid4().hex}@example.com"
    with pytest.raises(RuntimeError):
        with database.transaction() as session:
            customer = Customer(name="Rollback", email=email)
            customer.profile = Profile(address="Jl. Kampus")
            session.add(customer)
            session.flush()
            customer_id = customer.id
            raise RuntimeError("Simulasi kegagalan setelah flush lintas tabel")
    with database.transaction() as session:
        assert session.scalar(select(Customer).where(Customer.email == email)) is None
        assert session.scalar(select(Profile).where(Profile.customer_id == customer_id)) is None


def test_profile_is_one_to_one(database) -> None:
    customer = CustomerService(database).create("Profile", f"{uuid4().hex}@example.com")
    with database.transaction() as session:
        session.add(Profile(customer_id=customer.id))
    with pytest.raises(IntegrityError):
        with database.transaction() as session:
            session.add(Profile(customer_id=customer.id))


@pytest.fixture
def reservation(database):
    now = datetime.now(UTC)
    with database.transaction() as session:
        customer = Customer(name="Booking", email=f"{uuid4().hex}@example.com")
        cinema = Cinema(name="Test Cinema", address="Campus")
        studio = Studio(name="Studio 1", cinema=cinema)
        other_studio = Studio(name="Studio 2", cinema=cinema)
        movie = Movie(title="Test Movie", duration_minutes=120)
        showtime = Showtime(
            movie=movie,
            studio=studio,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
            base_price=Decimal("50000.00"),
        )
        seat = Seat(studio=studio, seat_row="A", seat_number=1)
        other_seat = Seat(studio=other_studio, seat_row="A", seat_number=1)
        booking = Booking(
            code=uuid4().hex,
            customer=customer,
            total_amount=Decimal("50000.00"),
            expires_at=now + timedelta(minutes=15),
        )
        session.add_all([showtime, seat, other_seat, booking])
        session.flush()
        return booking.id, showtime.id, seat.id, other_seat.id, other_studio.id


def add_ticket(database, booking_id, showtime_id, seat_id, **kwargs):
    with database.transaction() as session:
        ticket = Ticket(
            booking_id=booking_id,
            showtime_id=showtime_id,
            seat_id=seat_id,
            price=Decimal("50000.00"),
            **kwargs,
        )
        session.add(ticket)
        session.flush()
        return ticket.id


@pytest.mark.parametrize("status", [TicketStatus.RESERVED, TicketStatus.PAID])
def test_active_seat_is_unique(database, reservation, status) -> None:
    booking_id, showtime_id, seat_id, _, _ = reservation
    add_ticket(database, booking_id, showtime_id, seat_id, status=status)
    with pytest.raises(IntegrityError) as error:
        add_ticket(database, booking_id, showtime_id, seat_id)
    assert error.value.orig.sqlstate == "23505"


@pytest.mark.parametrize("status", [TicketStatus.CANCELLED, TicketStatus.EXPIRED])
def test_inactive_ticket_releases_seat(database, reservation, status) -> None:
    booking_id, showtime_id, seat_id, _, _ = reservation
    add_ticket(database, booking_id, showtime_id, seat_id, status=status)
    add_ticket(database, booking_id, showtime_id, seat_id)
    with database.transaction() as session:
        count = session.scalar(
            select(func.count()).select_from(Ticket).where(Ticket.booking_id == booking_id)
        )
        assert count == 2


def test_wrong_studio_rejected(database, reservation) -> None:
    booking_id, showtime_id, _, other_seat_id, _ = reservation
    with pytest.raises(IntegrityError) as error:
        add_ticket(database, booking_id, showtime_id, other_seat_id)
    assert error.value.orig.sqlstate == "23514"


@pytest.mark.parametrize("model", [Seat, Showtime])
def test_referenced_studio_cannot_change(database, reservation, model) -> None:
    booking_id, showtime_id, seat_id, _, other_studio_id = reservation
    add_ticket(database, booking_id, showtime_id, seat_id)
    entity_id = seat_id if model is Seat else showtime_id
    with pytest.raises(IntegrityError) as error:
        with database.transaction() as session:
            entity = session.get(model, entity_id)
            entity.studio_id = other_studio_id
    assert error.value.orig.sqlstate == "23514"
