"""Dataclass pembawa data; query SQL ditulis eksplisit di repository."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import BookingStatus, TicketStatus
from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Booking(Record):
    code: str
    customer_id: int
    status: BookingStatus
    total_amount: Decimal
    expires_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", BookingStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class Ticket(Record):
    booking_id: int
    showtime_id: int
    seat_id: int
    price: Decimal
    status: TicketStatus

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", TicketStatus(self.status))
