"""Layanan domain cinema, studio, dan seat: validasi, transaksi, dan soft delete."""

import re
from collections import Counter
from collections.abc import Iterable

from psycopg import Connection
from psycopg.errors import UniqueViolation

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio, StudioLayout
from cinema_ticketing.modules.cinemas.repository import (
    CinemaRepository,
    SeatRepository,
    StudioRepository,
)
from cinema_ticketing.shared.service import ReadService
from cinema_ticketing.shared.validators import required_text

SEAT_ROW_PATTERN = re.compile(r"[A-Z]{1,3}")
MAX_SEAT_NUMBER = 32767  # seats.seat_number bertipe SMALLINT.
MAX_SEATS_PER_LAYOUT = 16_383  # Empat parameter per kursi dalam satu INSERT.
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


def normalize_seat_row(value: str) -> str:
    if not isinstance(value, str):
        raise ValidationError("Baris kursi harus berupa teks.")
    row = value.strip().upper()
    if not SEAT_ROW_PATTERN.fullmatch(row):
        raise ValidationError("Baris kursi harus 1–3 huruf, contoh 'A' atau 'AA'.")
    return row


def validate_seat_number(value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError("Nomor kursi harus bilangan bulat.")
    if not 1 <= value <= MAX_SEAT_NUMBER:
        raise ValidationError(f"Nomor kursi harus antara 1 dan {MAX_SEAT_NUMBER}.")
    return value


def normalize_seat_class(value: str) -> str:
    value = value.strip().upper()
    if not value or len(value) > 16:
        raise ValidationError("Kelas kursi wajib diisi, maksimal 16 karakter.")
    return value


def parse_seat_rows(rows: list[str] | str) -> list[str]:
    """Terima list baris ('AA', 'B'), huruf tunggal 'C', atau rentang 'A-E'."""
    if isinstance(rows, str):
        spec = rows.strip().upper()
        if not spec:
            raise ValidationError("Baris kursi wajib diisi.")
        if "-" in spec:
            start, _, end = spec.partition("-")
            if not (len(start) == len(end) == 1 and "A" <= start <= "Z" and "A" <= end <= "Z"):
                raise ValidationError("Rentang baris harus satu huruf, contoh 'A-E'.")
            if start > end:
                raise ValidationError("Awal rentang baris tidak boleh setelah akhirnya.")
            expanded = [chr(code) for code in range(ord(start), ord(end) + 1)]
        else:
            expanded = [spec]
    elif isinstance(rows, list):
        if not rows:
            raise ValidationError("Baris kursi wajib diisi.")
        expanded = rows
    else:
        raise ValidationError("Baris kursi harus list atau string rentang, contoh 'A-E'.")
    normalized = [normalize_seat_row(row) for row in expanded]
    duplicates = sorted(row for row, count in Counter(normalized).items() if count > 1)
    if duplicates:
        raise ValidationError(f"Baris kursi duplikat: {', '.join(duplicates)}.")
    return normalized


def build_studio_layout(studio: Studio, seats: Iterable[Seat]) -> StudioLayout:
    """Kelompokkan kursi per baris; tiap baris terurut nomor kursi."""
    grouped: dict[str, list[Seat]] = {}
    for seat in seats:
        grouped.setdefault(seat.seat_row, []).append(seat)
    ordered = {
        row: sorted(grouped[row], key=lambda seat: seat.seat_number) for row in sorted(grouped)
    }
    return StudioLayout(
        studio=studio,
        total_capacity=sum(len(row_seats) for row_seats in ordered.values()),
        rows=ordered,
    )


def require_active_studio(connection: Connection, studio_id: int) -> Studio:
    """Kunci bioskop lalu studio agar status aktif berlaku sampai transaksi selesai."""
    studios = StudioRepository(connection)
    existing = studios.get(studio_id)
    if existing is None:
        raise NotFoundError(f"Studio dengan ID {studio_id} tidak ditemukan.")
    cinema = CinemaRepository(connection).lock(existing.cinema_id, shared=True)
    if cinema is None or not cinema.is_active:
        raise ConflictError("Bioskop tidak aktif.")
    studio = studios.lock(studio_id, shared=True)
    if studio is None or not studio.is_active or studio.cinema_id != cinema.id:
        raise ConflictError("Studio tidak aktif atau lokasinya telah berubah.")
    return studio


class CinemaService(ReadService[Cinema]):
    repository_type = CinemaRepository
    read_permission = Permission.CATALOG_READ

    def create(self, name: str, address: str, city: str | None = None) -> Cinema:
        name = required_text(name, "Nama bioskop", max_length=120)
        address = required_text(address, "Alamat", max_length=500)
        city = normalize_city(city)
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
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
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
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
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            cinema_repository = CinemaRepository(connection)
            cinema = cinema_repository.lock(cinema_id)
            if cinema is None:
                raise NotFoundError(f"Bioskop dengan ID {cinema_id} tidak ditemukan.")
            if not cinema.is_active:
                return
            seat_repository = SeatRepository(connection)
            if seat_repository.has_live_bookings(cinema_id=cinema_id):
                raise ConflictError("Bioskop memiliki reservasi aktif atau booking lunas.")
            studio_repository = StudioRepository(connection)
            seat_repository.deactivate_by_cinema(cinema_id)
            studio_repository.deactivate_by_cinema(cinema_id)
            cinema_repository.deactivate(cinema_id)

    def list_active(
        self, city: str | None = None, *, limit: int = 100, offset: int = 0
    ) -> list[Cinema]:
        city = normalize_city(city)
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_active(city, limit=limit, offset=offset)

    def list_filtered(
        self, city: str | None = None, *, active_only: bool, limit: int = 100, offset: int = 0
    ) -> list[Cinema]:
        city = normalize_city(city)
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_filtered(
                city, active_only=active_only, limit=limit, offset=offset
            )


class StudioService(ReadService[Studio]):
    repository_type = StudioRepository
    read_permission = Permission.CATALOG_READ

    @staticmethod
    def _require_active_cinema(connection: Connection, cinema_id: int) -> None:
        cinema = CinemaRepository(connection).lock(cinema_id, shared=True)
        if cinema is None:
            raise NotFoundError(f"Bioskop dengan ID {cinema_id} tidak ditemukan.")
        if not cinema.is_active:
            raise ConflictError("Bioskop tidak aktif sehingga studio tidak dapat dikelola.")

    def create(self, cinema_id: int, studio_name: str, studio_type: str = "REGULAR") -> Studio:
        studio_name = required_text(studio_name, "Nama studio", max_length=50)
        studio_type = normalize_studio_type(studio_type)
        try:
            with self._database.transaction(Permission.CATALOG_WRITE) as connection:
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
            with self._database.transaction(Permission.CATALOG_WRITE) as connection:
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
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            repository = StudioRepository(connection)
            studio = repository.get(studio_id)
            if studio is None:
                raise NotFoundError(f"Studio dengan ID {studio_id} tidak ditemukan.")
            CinemaRepository(connection).lock(studio.cinema_id, shared=True)
            studio = repository.lock(studio_id)
            if studio is None or not studio.is_active:
                return
            seats = SeatRepository(connection)
            if seats.has_live_bookings(studio_id=studio_id):
                raise ConflictError("Studio memiliki reservasi aktif atau booking lunas.")
            seats.deactivate_by_studio(studio_id)
            repository.deactivate(studio_id)

    def list_by_cinema(self, cinema_id: int, active_only: bool = True) -> list[Studio]:
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return StudioRepository(connection).list_by_cinema(cinema_id, active_only=active_only)


class SeatService(ReadService[Seat]):
    repository_type = SeatRepository
    read_permission = Permission.CATALOG_READ

    def list_by_studio(self, studio_id: int, active_only: bool = True) -> list[Seat]:
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            if StudioRepository(connection).get(studio_id) is None:
                raise NotFoundError(f"Studio dengan ID {studio_id} tidak ditemukan.")
            return self.repository_type(connection).list_by_studio(studio_id, active_only)

    def deactivate_seat(self, seat_id: int) -> None:
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            repository = self.repository_type(connection)
            seat = repository.get(seat_id)
            if seat is None:
                raise NotFoundError(f"Kursi dengan ID {seat_id} tidak ditemukan.")
            if not seat.is_active:
                return
            require_active_studio(connection, seat.studio_id)
            locked_seat = repository.lock(seat_id)
            if locked_seat is None or not locked_seat.is_active:
                return
            if locked_seat.studio_id != seat.studio_id:
                raise ConflictError("Studio kursi telah berubah.")
            if repository.has_live_bookings(seat_id=seat_id):
                raise ConflictError("Kursi memiliki reservasi aktif atau booking lunas.")
            repository.deactivate(seat_id)

    def create_seat(
        self, studio_id: int, seat_row: str, seat_number: int, seat_class: str = "REGULAR"
    ) -> Seat:
        seat_row = normalize_seat_row(seat_row)
        validate_seat_number(seat_number)
        seat_class = normalize_seat_class(seat_class)
        try:
            with self._database.transaction(Permission.CATALOG_WRITE) as connection:
                require_active_studio(connection, studio_id)
                return SeatRepository(connection).create(
                    studio_id, seat_row, seat_number, seat_class
                )
        except UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_seats_studio_id":
                raise ConflictError(
                    f"Kursi {seat_row}{seat_number} sudah ada di studio ini."
                ) from exc
            raise

    def generate_layout(
        self,
        studio_id: int,
        rows: list[str] | str,
        seats_per_row: int,
        seat_class: str = "REGULAR",
    ) -> list[Seat]:
        row_labels = parse_seat_rows(rows)
        validate_seat_number(seats_per_row)
        if len(row_labels) * seats_per_row > MAX_SEATS_PER_LAYOUT:
            raise ValidationError(f"Satu pembuatan denah maksimal {MAX_SEATS_PER_LAYOUT} kursi.")
        seat_class = normalize_seat_class(seat_class)
        plan = [
            (row, number, seat_class)
            for row in row_labels
            for number in range(1, seats_per_row + 1)
        ]
        try:
            with self._database.transaction(Permission.CATALOG_WRITE) as connection:
                require_active_studio(connection, studio_id)
                return SeatRepository(connection).batch_create(studio_id, plan)
        except UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_seats_studio_id":
                raise ConflictError("Studio sudah memiliki kursi pada baris yang diminta.") from exc
            raise

    def get_layout(self, studio_id: int) -> StudioLayout:
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            studio = require_active_studio(connection, studio_id)
            seats = SeatRepository(connection).list_by_studio(studio_id, active_only=True)
        return build_studio_layout(studio, seats)
