from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from psycopg import IntegrityError, sql

from cinema_ticketing.core.enums import TicketStatus
from cinema_ticketing.core.exceptions import ConflictError
from cinema_ticketing.modules.bookings.repository import BookingRepository, TicketRepository
from cinema_ticketing.modules.cinemas.repository import (
    CinemaRepository,
    SeatRepository,
    StudioRepository,
)
from cinema_ticketing.modules.customers.repository import CustomerRepository, ProfileRepository
from cinema_ticketing.modules.customers.service import CustomerService
from cinema_ticketing.modules.movies.repository import MovieRepository, ShowtimeRepository
from cinema_ticketing.modules.payments.repository import PaymentRepository

pytestmark = pytest.mark.integration


def test_customer_service_persists_and_rejects_duplicate_email(database) -> None:
    service = CustomerService(database)
    email = f"{uuid4().hex}@example.com"
    customer = service.create(" Demo ", f" {email.upper()} ", "+62 812-3456-7890")
    saved = service.get(customer.id)
    assert (saved.name, saved.email, saved.phone) == ("Demo", email, "+6281234567890")
    with pytest.raises(ConflictError):
        service.create("Other", email)
    assert service.get(customer.id).name == "Demo"


def test_transaction_rolls_back_customer_and_profile(database) -> None:
    email = f"{uuid4().hex}@example.com"
    with pytest.raises(RuntimeError):
        with database.transaction() as connection:
            customer_id = connection.execute(
                "INSERT INTO customers (name, email) VALUES (%s, %s) RETURNING id",
                ("Rollback", email),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO profile (customer_id, address) VALUES (%s, %s)",
                (customer_id, "Jl. Kampus"),
            )
            raise RuntimeError("Simulasi kegagalan setelah INSERT lintas tabel")
    with database.transaction() as connection:
        assert (
            connection.execute("SELECT id FROM customers WHERE email = %s", (email,)).fetchone()
            is None
        )
        assert (
            connection.execute(
                "SELECT id FROM profile WHERE customer_id = %s", (customer_id,)
            ).fetchone()
            is None
        )


def test_profile_is_one_to_one(database) -> None:
    customer = CustomerService(database).create("Profile", f"{uuid4().hex}@example.com")
    with database.transaction() as connection:
        connection.execute("INSERT INTO profile (customer_id) VALUES (%s)", (customer.id,))
    with pytest.raises(IntegrityError):
        with database.transaction() as connection:
            connection.execute("INSERT INTO profile (customer_id) VALUES (%s)", (customer.id,))


def test_user_input_is_bound_as_values(database) -> None:
    service = CustomerService(database)
    name = "Robert'); DROP TABLE customers;--"
    customer = service.create(name, f"{uuid4().hex}@example.com")
    assert service.get(customer.id).name == name
    with database.transaction() as connection:
        assert CustomerRepository(connection).find_by_email("' OR '1'='1") is None


@pytest.fixture
def reservation(database):
    now = datetime.now(UTC)
    with database.transaction() as connection:
        customer_id = connection.execute(
            "INSERT INTO customers (name, email) VALUES (%s, %s) RETURNING id",
            ("Booking", f"{uuid4().hex}@example.com"),
        ).fetchone()[0]
        cinema_id = connection.execute(
            "INSERT INTO cinemas (name, address) VALUES (%s, %s) RETURNING id",
            ("Test Cinema", "Campus"),
        ).fetchone()[0]
        studio_id = connection.execute(
            "INSERT INTO studios (cinema_id, name) VALUES (%s, %s) RETURNING id",
            (cinema_id, "Studio 1"),
        ).fetchone()[0]
        other_studio_id = connection.execute(
            "INSERT INTO studios (cinema_id, name) VALUES (%s, %s) RETURNING id",
            (cinema_id, "Studio 2"),
        ).fetchone()[0]
        movie_id = connection.execute(
            "INSERT INTO movies (title, duration_minutes) VALUES (%s, %s) RETURNING id",
            ("Test Movie", 120),
        ).fetchone()[0]
        showtime_id = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price)
            VALUES (%s, %s, %s, %s, %s) RETURNING id
            """,
            (
                movie_id,
                studio_id,
                now + timedelta(days=1),
                now + timedelta(days=1, hours=2),
                Decimal("50000.00"),
            ),
        ).fetchone()[0]
        seat_id = connection.execute(
            "INSERT INTO seats (studio_id, seat_row, seat_number) VALUES (%s, %s, %s) RETURNING id",
            (studio_id, "A", 1),
        ).fetchone()[0]
        other_seat_id = connection.execute(
            "INSERT INTO seats (studio_id, seat_row, seat_number) VALUES (%s, %s, %s) RETURNING id",
            (other_studio_id, "A", 1),
        ).fetchone()[0]
        booking_id = connection.execute(
            """
            INSERT INTO bookings (code, customer_id, total_amount, expires_at)
            VALUES (%s, %s, %s, %s) RETURNING id
            """,
            (uuid4().hex, customer_id, Decimal("50000.00"), now + timedelta(minutes=15)),
        ).fetchone()[0]
        return booking_id, showtime_id, seat_id, other_seat_id, other_studio_id


def add_ticket(database, booking_id, showtime_id, seat_id, status=TicketStatus.RESERVED):
    with database.transaction() as connection:
        return connection.execute(
            """
            INSERT INTO tickets (booking_id, showtime_id, seat_id, price, status)
            VALUES (%s, %s, %s, %s, %s) RETURNING id
            """,
            (booking_id, showtime_id, seat_id, Decimal("50000.00"), status.value),
        ).fetchone()[0]


@pytest.mark.parametrize("status", [TicketStatus.RESERVED, TicketStatus.PAID])
def test_active_seat_is_unique(database, reservation, status) -> None:
    booking_id, showtime_id, seat_id, _, _ = reservation
    add_ticket(database, booking_id, showtime_id, seat_id, status=status)
    with pytest.raises(IntegrityError) as error:
        add_ticket(database, booking_id, showtime_id, seat_id)
    assert error.value.sqlstate == "23505"


@pytest.mark.parametrize("status", [TicketStatus.CANCELLED, TicketStatus.EXPIRED])
def test_inactive_ticket_releases_seat(database, reservation, status) -> None:
    booking_id, showtime_id, seat_id, _, _ = reservation
    add_ticket(database, booking_id, showtime_id, seat_id, status=status)
    add_ticket(database, booking_id, showtime_id, seat_id)
    with database.transaction() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM tickets WHERE booking_id = %s", (booking_id,)
        ).fetchone()[0]
        assert count == 2


def test_wrong_studio_rejected(database, reservation) -> None:
    booking_id, showtime_id, _, other_seat_id, _ = reservation
    with pytest.raises(IntegrityError) as error:
        add_ticket(database, booking_id, showtime_id, other_seat_id)
    assert error.value.sqlstate == "23514"


@pytest.mark.parametrize("table", ["seats", "showtimes"])
def test_referenced_studio_cannot_change(database, reservation, table) -> None:
    booking_id, showtime_id, seat_id, _, other_studio_id = reservation
    add_ticket(database, booking_id, showtime_id, seat_id)
    entity_id = seat_id if table == "seats" else showtime_id
    with pytest.raises(IntegrityError) as error:
        with database.transaction() as connection:
            connection.execute(
                sql.SQL("UPDATE {} SET studio_id = %s WHERE id = %s").format(sql.Identifier(table)),
                (other_studio_id, entity_id),
            )
    assert error.value.sqlstate == "23514"


def test_sql_results_map_to_all_domain_dataclasses(database, reservation) -> None:
    booking_id, showtime_id, seat_id, _, _ = reservation
    add_ticket(database, booking_id, showtime_id, seat_id)
    with database.transaction() as connection:
        connection.execute(
            "INSERT INTO profile (customer_id) SELECT customer_id FROM bookings WHERE id = %s",
            (booking_id,),
        )
        connection.execute(
            """
            INSERT INTO payments (booking_id, reference, method, amount)
            VALUES (%s, %s, %s, %s)
            """,
            (booking_id, uuid4().hex, "simulation", Decimal("50000.00")),
        )
        for repository_type in (
            CustomerRepository,
            ProfileRepository,
            CinemaRepository,
            StudioRepository,
            SeatRepository,
            MovieRepository,
            ShowtimeRepository,
            BookingRepository,
            TicketRepository,
            PaymentRepository,
        ):
            repository = repository_type(connection)
            record = repository.list(limit=1)[0]
            assert isinstance(record, repository.model)
            assert repository.get(record.id) == record
        assert BookingRepository(connection).get(booking_id).total_amount == Decimal("50000.00")
