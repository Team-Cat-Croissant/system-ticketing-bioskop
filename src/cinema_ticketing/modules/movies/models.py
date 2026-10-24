from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cinema_ticketing.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from cinema_ticketing.modules.bookings.models import Ticket
    from cinema_ticketing.modules.cinemas.models import Studio


class Movie(TimestampMixin, Base):
    __tablename__ = "movies"
    __table_args__ = (CheckConstraint("duration_minutes > 0", name="positive_duration"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    synopsis: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int]
    age_rating: Mapped[str] = mapped_column(String(10), default="SU", server_default="SU")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    showtimes: Mapped[list["Showtime"]] = relationship(back_populates="movie")


class Showtime(TimestampMixin, Base):
    __tablename__ = "showtimes"
    __table_args__ = (
        UniqueConstraint("studio_id", "starts_at"),
        CheckConstraint("base_price >= 0", name="nonnegative_base_price"),
        CheckConstraint("ends_at > starts_at", name="valid_time_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id"), index=True)
    studio_id: Mapped[int] = mapped_column(ForeignKey("studios.id"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    base_price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    movie: Mapped[Movie] = relationship(back_populates="showtimes")
    studio: Mapped["Studio"] = relationship(back_populates="showtimes")
    tickets: Mapped[list["Ticket"]] = relationship(back_populates="showtime")
