"""Dataclass sesuai ERD_Final_Sistem_Ticketing_Bioskop.drawio."""

from dataclasses import dataclass

from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Cinema(Record):
    cinema_id: int
    name: str
    address: str
    city: str | None

    @property
    def id(self) -> int:
        return self.cinema_id


@dataclass(frozen=True, kw_only=True)
class Studio(Record):
    studio_id: int
    cinema_id: int
    studio_name: str
    studio_type: str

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

    @property
    def id(self) -> int:
        return self.seat_id
