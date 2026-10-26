"""Layanan domain cinema, studio, dan seat: validasi, transaksi, dan soft delete."""

import re

from psycopg import Connection
from psycopg.errors import UniqueViolation

from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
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
STUDIO_NAME_TAKEN = "Studio dengan nama tersebut sudah ada di bioskop ini."


def normalize_city(value: str | None) -> str | None:
    """Kota opsional: kosong dibuat NULL agar filter kota konsisten."""
    if value is None or not value.strip():
        return None
    return required_text(value, "Kota", max_length=80)


def normalize_studio_type(value: str) -> str:
    value = value.strip().upper()
    if not value or len(value) > 30:
        raise ValidationError("Tipe studio wajib diisi, maksimal 30 karakter.")
    return value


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

    @staticmethod
    def _require_active_cinema(connection: Connection, cinema_id: int) -> None:
        cinema = CinemaRepository(connection).get(cinema_id)
        if cinema is None:
            raise NotFoundError(f"Bioskop dengan ID {cinema_id} tidak ditemukan.")
        if not cinema.is_active:
            raise ConflictError("Bioskop tidak aktif sehingga studio tidak dapat dikelola.")

    def create(
        self, cinema_id: int, studio_name: str, studio_type: str = "REGULAR"
    ) -> Studio:
        studio_name = required_text(studio_name, "Nama studio", max_length=50)
        studio_type = normalize_studio_type(studio_type)
        try:
            with self._database.transaction() as connection:
                self._require_active_cinema(connection, cinema_id)
                return StudioRepository(connection).create(cinema_id, studio_name, studio_type)
        except UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_studios_cinema_id":
                raise ConflictError(STUDIO_NAME_TAKEN) from exc
            raise

    def update(
        self,
        studio_id: int,
        studio_name: str | None = None,
        studio_type: str | None = None,
    ) -> Studio:
        if studio_name is not None:
            studio_name = required_text(studio_name, "Nama studio", max_length=50)
        if studio_type is not None:
            studio_type = normalize_studio_type(studio_type)
        try:
            with self._database.transaction() as connection:
                repository = StudioRepository(connection)
                studio = repository.get(studio_id)
                if studio is None:
                    raise NotFoundError(f"Studio dengan ID {studio_id} tidak ditemukan.")
                if not studio.is_active:
                    raise ConflictError("Studio sudah dinonaktifkan dan tidak dapat diubah.")
                if studio_name is None and studio_type is None:
                    return studio
                updated = repository.update(
                    studio_id, studio_name=studio_name, studio_type=studio_type
                )
                if updated is None:
                    raise ConflictError("Studio sudah dinonaktifkan dan tidak dapat diubah.")
                return updated
        except UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_studios_cinema_id":
                raise ConflictError(STUDIO_NAME_TAKEN) from exc
            raise

    def deactivate(self, studio_id: int) -> None:
        """Nonaktifkan studio beserta seluruh kursinya dalam satu transaksi."""
        with self._database.transaction() as connection:
            repository = StudioRepository(connection)
            studio = repository.get(studio_id)
            if studio is None:
                raise NotFoundError(f"Studio dengan ID {studio_id} tidak ditemukan.")
            if not studio.is_active:
                return
            SeatRepository(connection).deactivate_by_studio(studio_id)
            repository.deactivate(studio_id)

    def list_by_cinema(self, cinema_id: int, active_only: bool = True) -> list[Studio]:
        with self._database.transaction() as connection:
            return StudioRepository(connection).list_by_cinema(cinema_id, active_only=active_only)


class SeatService(ReadService[Seat]):
    repository_type = SeatRepository
