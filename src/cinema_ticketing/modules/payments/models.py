"""Dataclass pembawa data; query SQL ditulis eksplisit di repository."""

from dataclasses import dataclass
from decimal import Decimal

from cinema_ticketing.core.enums import PaymentStatus
from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Payment(Record):
    booking_id: int
    reference: str
    method: str
    amount: Decimal
    status: PaymentStatus

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", PaymentStatus(self.status))
