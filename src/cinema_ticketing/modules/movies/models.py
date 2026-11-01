"""Dataclass domain Movie dan Showtime sesuai ERD final."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import ShowtimeStatus
from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Movie(Record):
    movie_id: int
    title: str
    duration_minutes: int
    genre: str | None
    age_rating: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @property
    def id(self) -> int:
        return self.movie_id


@dataclass(frozen=True, kw_only=True)
class Showtime(Record):
    showtime_id: int
    movie_id: int
    studio_id: int
    starts_at: datetime
    ends_at: datetime
    base_price: Decimal
    status: ShowtimeStatus
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @property
    def id(self) -> int:
        return self.showtime_id

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", ShowtimeStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class SeatAvailability(Record):
    """Status ketersediaan satu kursi fisik pada jadwal tayang tertentu."""

    seat_id: int
    studio_id: int
    seat_row: str
    seat_number: int
    seat_class: str
    is_reserved: bool

    @property
    def id(self) -> int:
        return self.seat_id


@dataclass(frozen=True, kw_only=True)
class ShowtimeSeatAvailability:
    """Denah dan ketersediaan kursi jadwal tayang untuk dikonsumsi reservasi."""

    showtime: Showtime
    total_seats: int
    available_seats: int
    reserved_seats: int
    seats: list[SeatAvailability]
    rows: dict[str, list[SeatAvailability]]
