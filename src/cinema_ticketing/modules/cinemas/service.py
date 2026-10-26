"""Layanan domain cinema, studio, dan seat: validasi, transaksi, dan soft delete."""

import re

from cinema_ticketing.core.exceptions import ConflictError, NotFoundError
from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.modules.cinemas.repository import (
    CinemaRepository,
    SeatRepository,
    StudioRepository,
)
from cinema_ticketing.shared.service import ReadService
from cinema_ticketing.shared.validators import required_text

SEAT_ROW_PATTERN = re.compile(r"[A-Z]{1,3}")
MAX_SEAT_NUMBER = 32767  # seats.seat_number bertipe SMALLINT.


def normalize_city(value: str | None) -> str | None:
    """Kota opsional: kosong dibuat NULL agar filter kota konsisten."""
    if value is None or not value.strip():
        return None
    return required_text(value, "Kota", max_length=80)


class CinemaService(ReadService[Cinema]):
    repository_type = CinemaRepository

    def create(self, name: str, address: str, city: str | None = None) -> Cinema:
        name = required_text(name, "Nama bioskop", max_length=120)
        address = required_text(address, "Alamat", max_length=500)
        city = normalize_city(city)
        with self._database.transaction() as connection:
            return self.repository_type(connection).create(name, address, city)

    def update(
        self,
        cinema_id: int,
        name: str | None = None,
        address: str | None = None,
        city: str | None = None,
    ) -> Cinema:
        if name is not None:
            name = required_text(name, "Nama bioskop", max_length=120)
        if address is not None:
            address = required_text(address, "Alamat", max_length=500)
        if city is not None:
            city = required_text(city, "Kota", max_length=80)
        with self._database.transaction() as connection:
            repository = self.repository_type(connection)
            cinema = repository.get(cinema_id)
            if cinema is None:
                raise NotFoundError(f"Bioskop dengan ID {cinema_id} tidak ditemukan.")
            if not cinema.is_active:
                raise ConflictError("Bioskop sudah dinonaktifkan dan tidak dapat diubah.")
            if name is None and address is None and city is None:
                return cinema
            updated = repository.update(cinema_id, name=name, address=address, city=city)
            if updated is None:
                raise ConflictError("Bioskop sudah dinonaktifkan dan tidak dapat diubah.")
            return updated

    def deactivate(self, cinema_id: int) -> None:
        """Nonaktifkan bioskop beserta seluruh studio dan kursinya dalam satu transaksi."""
        with self._database.transaction() as connection:
            cinema_repository = CinemaRepository(connection)
            cinema = cinema_repository.get(cinema_id)
            if cinema is None:
                raise NotFoundError(f"Bioskop dengan ID {cinema_id} tidak ditemukan.")
            if not cinema.is_active:
                return
            seat_repository = SeatRepository(connection)
            studio_repository = StudioRepository(connection)
            seat_repository.deactivate_by_cinema(cinema_id)
            studio_repository.deactivate_by_cinema(cinema_id)
            cinema_repository.deactivate(cinema_id)

    def list_active(
        self, city: str | None = None, *, limit: int = 100, offset: int = 0
    ) -> list[Cinema]:
        city = normalize_city(city)
        with self._database.transaction() as connection:
            return self.repository_type(connection).list_active(city, limit=limit, offset=offset)


class StudioService(ReadService[Studio]):
    repository_type = StudioRepository


class SeatService(ReadService[Seat]):
    repository_type = SeatRepository
