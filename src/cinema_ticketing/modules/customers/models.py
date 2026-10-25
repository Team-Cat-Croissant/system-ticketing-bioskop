"""Dataclass pembawa data; query SQL ditulis eksplisit di repository."""

from dataclasses import dataclass
from datetime import date

from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Customer(Record):
    name: str
    email: str
    phone: str | None
    is_active: bool


@dataclass(frozen=True, kw_only=True)
class Profile(Record):
    customer_id: int
    address: str | None
    birth_date: date | None
