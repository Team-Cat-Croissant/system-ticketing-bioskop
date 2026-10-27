"""Dataclass sesuai ERD_Final_Sistem_Ticketing_Bioskop.drawio."""

from dataclasses import dataclass
from datetime import datetime

from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Cinema(Record):
    cinema_id: int
    name: str
    address: str
    city: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @property
    def id(self) -> int:
        return self.cinema_id


@dataclass(frozen=True, kw_only=True)
class Studio(Record):
    studio_id: int
    cinema_id: int
    studio_name: str
    studio_type: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @property
    def id(self) -> int:
        return self.studio_id


@dataclass(frozen=True, kw_only=True)
class Seat(Record):
    seat_id: int
    studio_id: int
    seat_row: str
    seat_number: int
    seat_class: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @property
    def id(self) -> int:
        return self.seat_id


@dataclass(frozen=True, kw_only=True)
class StudioLayout:
    """Denah kursi studio: baris terurut, kursi per baris terurut nomor."""

    studio: Studio
    total_capacity: int
    rows: dict[str, list[Seat]]
