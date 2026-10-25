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
    assert (saved.username, saved.email, saved.phone) == ("Demo", email, "+6281234567890")
    with pytest.raises(ConflictError):
        service.create("Other", email)
    assert service.get(customer.id).username == "Demo"


def test_transaction_rolls_back_customer_and_profile(database) -> None:
    email = f"{uuid4().hex}@example.com"
    with pytest.raises(RuntimeError):
        with database.transaction() as connection:
            customer_id = connection.execute(
                "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
                ("Rollback", email),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO profile (customer_id, full_name) VALUES (%s, %s)",
                (customer_id, "Jl. Kampus"),
            )
            raise RuntimeError("Simulasi kegagalan setelah INSERT lintas tabel")
    with database.transaction() as connection:
        assert (
            connection.execute(
                "SELECT customer_id FROM customers WHERE email = %s", (email,)
            ).fetchone()
            is None
        )
        assert (
            connection.execute(
                "SELECT profile_id FROM profile WHERE customer_id = %s", (customer_id,)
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
    assert service.get(customer.id).username == name
    with database.transaction() as connection:
        assert CustomerRepository(connection).find_by_email("' OR '1'='1") is None


@pytest.fixture
def reservation(database):
    now = datetime.now(UTC)
    with database.transaction() as connection:
        customer_id = connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            ("Booking", f"{uuid4().hex}@example.com"),
        ).fetchone()[0]
        cinema_id = connection.execute(
            "INSERT INTO cinemas (name, address) VALUES (%s, %s) RETURNING cinema_id",
            ("Test Cinema", "Campus"),
        ).fetchone()[0]
        studio_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Studio 1"),
        ).fetchone()[0]
        other_studio_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Studio 2"),
        ).fetchone()[0]
        movie_id = connection.execute(
            "INSERT INTO movies (title, duration_minutes) VALUES (%s, %s) RETURNING movie_id",
            ("Test Movie", 120),
        ).fetchone()[0]
        showtime_id = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price)
            VALUES (%s, %s, %s, %s, %s) RETURNING showtime_id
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
            """INSERT INTO seats (studio_id, seat_row, seat_number)
            VALUES (%s, %s, %s) RETURNING seat_id""",
            (studio_id, "A", 1),
        ).fetchone()[0]
        other_seat_id = connection.execute(
            """INSERT INTO seats (studio_id, seat_row, seat_number)
            VALUES (%s, %s, %s) RETURNING seat_id""",
            (other_studio_id, "A", 1),
        ).fetchone()[0]
        booking_id = connection.execute(
            """
            INSERT INTO bookings (booking_code, customer_id, total_amount, expires_at)
            VALUES (%s, %s, %s, %s) RETURNING booking_id
            """,
            (uuid4().hex[:24], customer_id, Decimal("50000.00"), now + timedelta(minutes=15)),
        ).fetchone()[0]
        return booking_id, showtime_id, seat_id, other_seat_id, other_studio_id


def add_ticket(database, booking_id, showtime_id, seat_id, status=TicketStatus.RESERVED):
    with database.transaction() as connection:
        return connection.execute(
            """
            INSERT INTO tickets (booking_id, showtime_id, seat_id, ticket_price, status)
            VALUES (%s, %s, %s, %s, %s) RETURNING ticket_id
            """,
            (booking_id, showtime_id, seat_id, Decimal("50000.00"), status.value),
        ).fetchone()[0]


@pytest.mark.parametrize("status", [TicketStatus.RESERVED, TicketStatus.ISSUED])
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
                sql.SQL("UPDATE {} SET studio_id = %s WHERE {} = %s").format(
                    sql.Identifier(table),
                    sql.Identifier("seat_id" if table == "seats" else "showtime_id"),
                ),
                (other_studio_id, entity_id),
            )
    assert error.value.sqlstate == "23514"


def test_sql_results_map_to_all_domain_dataclasses(database, reservation) -> None:
    booking_id, showtime_id, seat_id, _, _ = reservation
    add_ticket(database, booking_id, showtime_id, seat_id)
    with database.transaction() as connection:
        connection.execute(
            """INSERT INTO profile (customer_id)
            SELECT customer_id FROM bookings WHERE booking_id = %s""",
            (booking_id,),
        )
        connection.execute(
            """
            INSERT INTO payments (booking_id, provider_reference, payment_method, amount)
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


@pytest.mark.parametrize("use_correct_seat", [True, False])
def test_ticket_trigger_works_with_external_search_path(database, reservation, use_correct_seat):
    booking_id, showtime_id, seat_id, other_seat_id, _ = reservation
    parameters = (
        booking_id,
        showtime_id,
        seat_id if use_correct_seat else other_seat_id,
        Decimal("50000.00"),
    )
    query = """
        INSERT INTO system_ticketing_bioskop.tickets
            (booking_id, showtime_id, seat_id, ticket_price)
        VALUES (%s, %s, %s, %s) RETURNING ticket_id
    """
    if use_correct_seat:
        with database.transaction() as connection:
            connection.execute("SET LOCAL search_path TO public")
            assert connection.execute(query, parameters).fetchone()[0] > 0
    else:
        with pytest.raises(IntegrityError) as error:
            with database.transaction() as connection:
                connection.execute("SET LOCAL search_path TO public")
                connection.execute(query, parameters)
        assert error.value.sqlstate == "23514"


def test_username_is_unique(database) -> None:
    service = CustomerService(database)
    service.create("unique_username", f"{uuid4().hex}@example.com")
    with pytest.raises(ConflictError, match="Username"):
        service.create("unique_username", f"{uuid4().hex}@example.com")


def test_showtimes_cannot_overlap_in_same_studio(database, reservation) -> None:
    _, showtime_id, _, _, _ = reservation
    with pytest.raises(IntegrityError) as error:
        with database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price)
                SELECT movie_id, studio_id, starts_at + interval '30 minutes',
                       ends_at + interval '30 minutes', base_price
                FROM showtimes WHERE showtime_id = %s
            """,
                (showtime_id,),
            )
    assert error.value.sqlstate == "23P01"
    # Jadwal yang dimulai tepat ketika jadwal sebelumnya berakhir boleh dibuat.
    with database.transaction() as connection:
        next_id = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price)
            SELECT movie_id, studio_id, ends_at, ends_at + interval '2 hours', base_price
            FROM showtimes WHERE showtime_id = %s RETURNING showtime_id
        """,
            (showtime_id,),
        ).fetchone()[0]
        assert next_id != showtime_id


def test_booking_tickets_must_use_one_showtime(database, reservation) -> None:
    booking_id, showtime_id, seat_id, _, _ = reservation
    add_ticket(database, booking_id, showtime_id, seat_id)
    with database.transaction() as connection:
        next_id = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price)
            SELECT movie_id, studio_id, ends_at, ends_at + interval '2 hours', base_price
            FROM showtimes WHERE showtime_id = %s RETURNING showtime_id
        """,
            (showtime_id,),
        ).fetchone()[0]
    with pytest.raises(IntegrityError) as error:
        add_ticket(database, booking_id, next_id, seat_id)
    assert error.value.sqlstate == "23514"


def test_booking_has_at_most_one_successful_payment(database, reservation) -> None:
    booking_id = reservation[0]
    query = """
        INSERT INTO payments (booking_id, provider_reference, payment_method, amount, status)
        VALUES (%s, %s, 'simulation', 50000, %s)
    """
    with database.transaction() as connection:
        for status in ("FAILED", "FAILED", "SUCCESS"):
            connection.execute(query, (booking_id, uuid4().hex, status))
    with pytest.raises(IntegrityError) as error:
        with database.transaction() as connection:
            connection.execute(query, (booking_id, uuid4().hex, "SUCCESS"))
    assert error.value.sqlstate == "23505"
