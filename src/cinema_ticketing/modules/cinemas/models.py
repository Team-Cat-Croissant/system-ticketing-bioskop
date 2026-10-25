"""Dataclass pembawa data; query SQL ditulis eksplisit di repository."""

from dataclasses import dataclass

from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Cinema(Record):
    name: str
    address: str
    is_active: bool


@dataclass(frozen=True, kw_only=True)
class Studio(Record):
    cinema_id: int
    name: str
    is_active: bool


@dataclass(frozen=True, kw_only=True)
class Seat(Record):
    studio_id: int
    seat_row: str
    seat_number: int
    is_active: bool
