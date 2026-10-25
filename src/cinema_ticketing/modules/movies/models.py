"""Dataclass sesuai ERD_Final_Sistem_Ticketing_Bioskop.drawio."""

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
    created_at: datetime

    @property
    def id(self) -> int:
        return self.showtime_id

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", ShowtimeStatus(self.status))
