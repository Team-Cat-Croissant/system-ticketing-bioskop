from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cinema_ticketing.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from cinema_ticketing.modules.bookings.models import Ticket
    from cinema_ticketing.modules.movies.models import Showtime


class Cinema(TimestampMixin, Base):
    __tablename__ = "cinemas"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    studios: Mapped[list["Studio"]] = relationship(back_populates="cinema")


class Studio(TimestampMixin, Base):
    __tablename__ = "studios"
    __table_args__ = (UniqueConstraint("cinema_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cinema_id: Mapped[int] = mapped_column(ForeignKey("cinemas.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    cinema: Mapped[Cinema] = relationship(back_populates="studios")
    seats: Mapped[list["Seat"]] = relationship(back_populates="studio")
    showtimes: Mapped[list["Showtime"]] = relationship(back_populates="studio")


class Seat(TimestampMixin, Base):
    __tablename__ = "seats"
    __table_args__ = (
        UniqueConstraint("studio_id", "seat_row", "seat_number"),
        CheckConstraint("seat_number > 0", name="positive_seat_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    studio_id: Mapped[int] = mapped_column(ForeignKey("studios.id"), index=True)
    seat_row: Mapped[str] = mapped_column(String(5))
    seat_number: Mapped[int]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    studio: Mapped[Studio] = relationship(back_populates="seats")
    tickets: Mapped[list["Ticket"]] = relationship(back_populates="seat")
