from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cinema_ticketing.core.enums import BookingStatus, TicketStatus
from cinema_ticketing.database.base import Base, TimestampMixin, status_type

if TYPE_CHECKING:
    from cinema_ticketing.modules.cinemas.models import Seat
    from cinema_ticketing.modules.customers.models import Customer
    from cinema_ticketing.modules.movies.models import Showtime
    from cinema_ticketing.modules.payments.models import Payment


class Booking(TimestampMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (CheckConstraint("total_amount >= 0", name="nonnegative_total"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    status: Mapped[BookingStatus] = mapped_column(
        status_type(BookingStatus, "booking_status"),
        default=BookingStatus.PENDING,
        server_default="pending",
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    customer: Mapped["Customer"] = relationship(back_populates="bookings")
    tickets: Mapped[list["Ticket"]] = relationship(back_populates="booking")
    payments: Mapped[list["Payment"]] = relationship(back_populates="booking")


class Ticket(TimestampMixin, Base):
    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint("price >= 0", name="nonnegative_price"),
        Index(
            "uq_tickets_active_showtime_seat",
            "showtime_id",
            "seat_id",
            unique=True,
            postgresql_where=text("status IN ('reserved', 'paid')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), index=True)
    showtime_id: Mapped[int] = mapped_column(ForeignKey("showtimes.id"), index=True)
    seat_id: Mapped[int] = mapped_column(ForeignKey("seats.id"), index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    status: Mapped[TicketStatus] = mapped_column(
        status_type(TicketStatus, "ticket_status"),
        default=TicketStatus.RESERVED,
        server_default="reserved",
    )

    booking: Mapped[Booking] = relationship(back_populates="tickets")
    showtime: Mapped["Showtime"] = relationship(back_populates="tickets")
    seat: Mapped["Seat"] = relationship(back_populates="tickets")
