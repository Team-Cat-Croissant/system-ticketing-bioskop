"""Dataclass sesuai ERD_Final_Sistem_Ticketing_Bioskop.drawio."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import PaymentStatus
from cinema_ticketing.database.base import Record
from cinema_ticketing.modules.bookings.models import Booking, Ticket


@dataclass(frozen=True, kw_only=True)
class Payment(Record):
    payment_id: int
    booking_id: int
    provider_reference: str
    payment_method: str
    amount: Decimal
    status: PaymentStatus
    paid_at: datetime | None
    created_at: datetime

    @property
    def id(self) -> int:
        return self.payment_id

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", PaymentStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class PaymentResult:
    """Hasil satu percobaan pembayaran beserta status booking/tiket setelahnya."""

    payment: Payment
    booking: Booking
    tickets: list[Ticket]

    @property
    def id(self) -> int:
        return self.payment.payment_id

    @property
    def is_successful(self) -> bool:
        return self.payment.status == PaymentStatus.SUCCESS
