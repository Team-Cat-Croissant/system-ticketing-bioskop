from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cinema_ticketing.core.enums import PaymentStatus
from cinema_ticketing.database.base import Base, TimestampMixin, status_type

if TYPE_CHECKING:
    from cinema_ticketing.modules.bookings.models import Booking


class Payment(TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount > 0", name="positive_amount"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), index=True)
    reference: Mapped[str] = mapped_column(String(64), unique=True)
    method: Mapped[str] = mapped_column(String(30))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    status: Mapped[PaymentStatus] = mapped_column(
        status_type(PaymentStatus, "payment_status"),
        default=PaymentStatus.PENDING,
        server_default="pending",
    )

    booking: Mapped["Booking"] = relationship(back_populates="payments")
