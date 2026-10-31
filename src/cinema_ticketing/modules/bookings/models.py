"""Dataclass sesuai ERD_Final_Sistem_Ticketing_Bioskop.drawio."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import BookingStatus, TicketStatus
from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Booking(Record):
    booking_id: int
    customer_id: int
    booking_code: str
    status: BookingStatus
    total_amount: Decimal
    expires_at: datetime
    created_at: datetime

    @property
    def id(self) -> int:
        return self.booking_id

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", BookingStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class Ticket(Record):
    ticket_id: int
    booking_id: int
    showtime_id: int
    seat_id: int
    ticket_price: Decimal
    status: TicketStatus
    issued_at: datetime | None
    created_at: datetime

    @property
    def id(self) -> int:
        return self.ticket_id

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", TicketStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class BookingWithTickets:
    """Agregat pemesanan tiket yang memuat data booking dan seluruh tiketnya."""

    booking: Booking
    tickets: list[Ticket]

    @property
    def id(self) -> int:
        return self.booking.booking_id
