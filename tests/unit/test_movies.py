"""Unit test domain katalog film dan jadwal tayang."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.enums import ShowtimeStatus
from cinema_ticketing.core.exceptions import ConflictError, ValidationError
from cinema_ticketing.modules.movies import service as movie_module
from cinema_ticketing.modules.movies.models import (
    Movie,
    SeatAvailability,
    Showtime,
    ShowtimeSeatAvailability,
)
from cinema_ticketing.modules.movies.service import group_seat_availability_by_rows
from cinema_ticketing.modules.movies.validators import (
    validate_age_rating,
    validate_base_price,
    validate_duration_minutes,
    validate_future_showtime,
    validate_genre,
    validate_movie_title,
    validate_showtime_range,
)

TIMESTAMP = datetime(2026, 1, 1, tzinfo=UTC)


def test_validate_movie_title_valid() -> None:
    assert validate_movie_title(" Inception ") == "Inception"
    assert validate_movie_title("Avatar 2") == "Avatar 2"


@pytest.mark.parametrize("invalid_title", ["", "   ", "A" * 201])
def test_validate_movie_title_invalid(invalid_title: str) -> None:
    with pytest.raises(ValidationError):
        validate_movie_title(invalid_title)


def test_validate_duration_minutes_valid() -> None:
    assert validate_duration_minutes(120) == 120
    assert validate_duration_minutes(1) == 1
    assert validate_duration_minutes(600) == 600


@pytest.mark.parametrize("invalid_duration", [0, -10, 601, "120", True, None])
def test_validate_duration_minutes_invalid(invalid_duration) -> None:
    with pytest.raises(ValidationError):
        validate_duration_minutes(invalid_duration)


def test_validate_genre_valid() -> None:
    assert validate_genre(" Action / Sci-Fi ") == "Action / Sci-Fi"
    assert validate_genre(None) is None
    assert validate_genre("   ") is None


def test_validate_genre_too_long() -> None:
    with pytest.raises(ValidationError):
        validate_genre("A" * 61)


def test_validate_age_rating_valid() -> None:
    assert validate_age_rating(" su ") == "SU"
    assert validate_age_rating("13+") == "13+"
    assert validate_age_rating("17+") == "17+"


@pytest.mark.parametrize("invalid_rating", ["", "   ", "A" * 11])
def test_validate_age_rating_invalid(invalid_rating: str) -> None:
    with pytest.raises(ValidationError):
        validate_age_rating(invalid_rating)


def test_validate_base_price_valid() -> None:
    assert validate_base_price(50000) == Decimal("50000.00")
    assert validate_base_price("45000.5") == Decimal("45000.50")
    assert validate_base_price(Decimal("35000.00")) == Decimal("35000.00")
    assert validate_base_price(0) == Decimal("0.00")


@pytest.mark.parametrize("invalid_price", [-1000, "-500.00", "invalid", None, object()])
def test_validate_base_price_invalid(invalid_price) -> None:
    with pytest.raises(ValidationError):
        validate_base_price(invalid_price)


def test_validate_showtime_range_valid() -> None:
    now = datetime.now(UTC)
    validate_showtime_range(now, now + timedelta(hours=2))


def test_validate_showtime_range_invalid_order() -> None:
    now = datetime.now(UTC)
    with pytest.raises(ValidationError, match="setelah waktu mulai"):
        validate_showtime_range(now + timedelta(hours=2), now)
    with pytest.raises(ValidationError, match="setelah waktu mulai"):
        validate_showtime_range(now, now)


def test_validate_showtime_range_naive_raises() -> None:
    naive_start = datetime(2026, 12, 1, 10, 0)
    naive_end = datetime(2026, 12, 1, 12, 0)
    with pytest.raises(ValidationError, match="timezone"):
        validate_showtime_range(naive_start, naive_end)


def test_validate_future_showtime_valid() -> None:
    future = datetime.now(UTC) + timedelta(days=1)
    validate_future_showtime(future)


def test_validate_future_showtime_past_raises() -> None:
    past = datetime.now(UTC) - timedelta(minutes=5)
    with pytest.raises(ValidationError, match="waktu mendatang"):
        validate_future_showtime(past)


def test_validate_future_showtime_naive_raises() -> None:
    with pytest.raises(ValidationError, match="timezone"):
        validate_future_showtime(datetime(2027, 1, 1))


def test_group_seat_availability_by_rows() -> None:
    seats = [
        SeatAvailability(
            seat_id=3,
            studio_id=1,
            seat_row="B",
            seat_number=1,
            seat_class="REGULAR",
            is_reserved=False,
        ),
        SeatAvailability(
            seat_id=1,
            studio_id=1,
            seat_row="A",
            seat_number=2,
            seat_class="REGULAR",
            is_reserved=True,
        ),
        SeatAvailability(
            seat_id=2,
            studio_id=1,
            seat_row="A",
            seat_number=1,
            seat_class="REGULAR",
            is_reserved=False,
        ),
    ]
    grouped = group_seat_availability_by_rows(seats)
    assert list(grouped.keys()) == ["A", "B"]
    assert [s.seat_number for s in grouped["A"]] == [1, 2]
    assert [s.seat_number for s in grouped["B"]] == [1]


def test_movie_dataclass() -> None:
    now = datetime.now(UTC)
    movie = Movie(
        movie_id=1,
        title="Inception",
        duration_minutes=148,
        genre="Sci-Fi",
        age_rating="13+",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    assert movie.id == 1
    assert movie.title == "Inception"
    assert movie.duration_minutes == 148


def test_showtime_seat_availability_dataclass() -> None:
    now = datetime.now(UTC)
    showtime = Showtime(
        showtime_id=1,
        movie_id=10,
        studio_id=5,
        starts_at=now,
        ends_at=now + timedelta(hours=2),
        base_price=Decimal("50000.00"),
        status=ShowtimeStatus.SCHEDULED,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    s1 = SeatAvailability(
        seat_id=1,
        studio_id=5,
        seat_row="A",
        seat_number=1,
        seat_class="REGULAR",
        is_reserved=False,
    )
    s2 = SeatAvailability(
        seat_id=2,
        studio_id=5,
        seat_row="A",
        seat_number=2,
        seat_class="REGULAR",
        is_reserved=True,
    )
    availability = ShowtimeSeatAvailability(
        showtime=showtime,
        total_seats=2,
        available_seats=1,
        reserved_seats=1,
        seats=[s1, s2],
        rows={"A": [s1, s2]},
    )
    assert availability.total_seats == 2
    assert availability.available_seats == 1
    assert availability.reserved_seats == 1
    assert availability.showtime.id == 1


@pytest.mark.parametrize("has_paid_booking", [True, False])
def test_showtime_cancellation_preserves_paid_bookings_and_cancels_pending(
    transaction_db,
    monkeypatch,
    has_paid_booking,
):
    database, connection = transaction_db
    service = movie_module.ShowtimeService(database)
    showtimes = Mock()
    service.repository_type = Mock(return_value=showtimes)
    showtimes.lock.return_value = Mock(status=ShowtimeStatus.SCHEDULED)
    showtimes.has_paid_bookings.return_value = has_paid_booking
    bookings = Mock()
    bookings.cancel_pending_by_showtime.return_value = [9]
    monkeypatch.setattr(movie_module, "BookingRepository", Mock(return_value=bookings))

    if has_paid_booking:
        with pytest.raises(ConflictError, match="booking lunas"):
            service.cancel(7)
        showtimes.update_status.assert_not_called()
        bookings.cancel_pending_by_showtime.assert_not_called()
        connection.execute.assert_not_called()
    else:
        assert service.cancel(7) is showtimes.update_status.return_value
        showtimes.update_status.assert_called_once_with(7, ShowtimeStatus.CANCELLED)
        bookings.cancel_pending_by_showtime.assert_called_once_with([7])
        assert [query.args[1] for query in connection.execute.call_args_list] == [
            ("showtime.cancel", 7),
            ("booking.cancel", [9]),
        ]
    database.transaction.assert_called_once_with(Permission.CATALOG_WRITE)


def test_showtime_cannot_complete_before_end(transaction_db):
    database, _ = transaction_db
    service = movie_module.ShowtimeService(database)
    showtimes = Mock()
    service.repository_type = Mock(return_value=showtimes)
    showtimes.lock.return_value = Mock(
        status=ShowtimeStatus.SCHEDULED,
        ends_at=datetime.now(UTC) + timedelta(hours=1),
    )
    with pytest.raises(ConflictError, match="setelah penayangan berakhir"):
        service.complete(7)
    showtimes.update_status.assert_not_called()
