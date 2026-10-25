"""Dataclass pembawa data; query SQL ditulis eksplisit di repository."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Movie(Record):
    title: str
    synopsis: str | None
    duration_minutes: int
    age_rating: str
    is_active: bool


@dataclass(frozen=True, kw_only=True)
class Showtime(Record):
    movie_id: int
    studio_id: int
    starts_at: datetime
    ends_at: datetime
    base_price: Decimal
    is_active: bool
