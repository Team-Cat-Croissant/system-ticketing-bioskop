"""Model data domain Booking & Ticket sesuai ERD database."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import BookingStatus, TicketStatus
from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Booking(Record):
    """Entity pemesanan tiket bioskop (subclass dari Record)."""

    booking_id: int
    customer_id: int
    booking_code: str
    status: BookingStatus
    total_amount: Decimal
    expires_at: datetime
    created_at: datetime

    @property
    def id(self) -> int:
        """Identifier unik booking (primary key)."""
        return self.booking_id

    def __post_init__(self) -> None:
        """Normalisasi status ke enum BookingStatus."""
        object.__setattr__(self, "status", BookingStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class Ticket(Record):
    """Entity lembar tiket per kursi bioskop (subclass dari Record)."""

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
        """Identifier unik tiket (primary key)."""
        return self.ticket_id

    def __post_init__(self) -> None:
        """Normalisasi status ke enum TicketStatus."""
        object.__setattr__(self, "status", TicketStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class BookingWithTickets:
    """Aggregate Root yang menyatukan Booking dan list Ticket terkait (Composition)."""

    booking: Booking
    tickets: list[Ticket]

    @property
    def id(self) -> int:
        """Identifier pemesanan sebagai identitas agregat."""
        return self.booking.booking_id
