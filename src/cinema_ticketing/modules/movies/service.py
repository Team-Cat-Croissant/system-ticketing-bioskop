"""Layanan domain film dan jadwal tayang: validasi, manajemen jadwal, dan denah kursi."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from psycopg import Connection
from psycopg.errors import ExclusionViolation, IntegrityError

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.enums import ShowtimeStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.database.connection import record_staff_action, record_staff_actions
from cinema_ticketing.modules.bookings.repository import BookingRepository
from cinema_ticketing.modules.cinemas.service import require_active_studio
from cinema_ticketing.modules.movies.models import (
    Movie,
    SeatAvailability,
    Showtime,
    ShowtimeSeatAvailability,
)
from cinema_ticketing.modules.movies.repository import MovieRepository, ShowtimeRepository
from cinema_ticketing.modules.movies.validators import (
    validate_age_rating,
    validate_base_price,
    validate_duration_minutes,
    validate_future_showtime,
    validate_genre,
    validate_movie_title,
    validate_showtime_range,
)
from cinema_ticketing.shared.service import ReadService
from cinema_ticketing.shared.validators import validate_limit, validate_offset


def _cancel_pending_bookings(connection: Connection, showtime_ids: list[int]) -> None:
    ids = BookingRepository(connection).cancel_pending_by_showtime(showtime_ids)
    record_staff_actions(connection, "booking.cancel", ids)


def group_seat_availability_by_rows(
    seats: list[SeatAvailability],
) -> dict[str, list[SeatAvailability]]:
    """Mengelompokkan kursi per baris dan mengurutkan berdasarkan nomor kursi."""
    rows: dict[str, list[SeatAvailability]] = {}
    for seat in seats:
        rows.setdefault(seat.seat_row, []).append(seat)
    for row_letter in rows:
        rows[row_letter].sort(key=lambda s: s.seat_number)
    return dict(sorted(rows.items()))


class MovieService(ReadService[Movie]):
    repository_type = MovieRepository
    read_permission = Permission.CATALOG_READ

    def create(
        self,
        title: str,
        duration_minutes: int,
        genre: str | None = None,
        age_rating: str = "SU",
    ) -> Movie:
        valid_title = validate_movie_title(title)
        valid_duration = validate_duration_minutes(duration_minutes)
        valid_genre = validate_genre(genre)
        valid_age_rating = validate_age_rating(age_rating)

        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            return self.repository_type(connection).create(
                title=valid_title,
                duration_minutes=valid_duration,
                genre=valid_genre,
                age_rating=valid_age_rating,
            )

    def update(
        self,
        movie_id: int,
        *,
        title: str | None = None,
        duration_minutes: int | None = None,
        genre: str | None = None,
        age_rating: str | None = None,
    ) -> Movie:
        valid_title = validate_movie_title(title) if title is not None else None
        valid_duration = (
            validate_duration_minutes(duration_minutes) if duration_minutes is not None else None
        )
        valid_genre = validate_genre(genre) if genre is not None else None
        valid_age_rating = validate_age_rating(age_rating) if age_rating is not None else None

        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            repo = self.repository_type(connection)
            existing = repo.get(movie_id)
            if existing is None:
                raise NotFoundError(f"Film dengan ID {movie_id} tidak ditemukan.")

            updated = repo.update(
                movie_id,
                title=valid_title,
                duration_minutes=valid_duration,
                genre=valid_genre,
                age_rating=valid_age_rating,
            )
            if updated is None:
                raise NotFoundError(f"Film dengan ID {movie_id} tidak ditemukan.")
            return updated

    def deactivate(self, movie_id: int, *, cancel_upcoming_showtimes: bool = True) -> None:
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            movie_repo = self.repository_type(connection)
            movie = movie_repo.lock(movie_id)
            if movie is None:
                raise NotFoundError(f"Film dengan ID {movie_id} tidak ditemukan.")

            if cancel_upcoming_showtimes:
                schedules = ShowtimeRepository(connection)
                showtime_ids = schedules.lock_upcoming_by_movie(movie_id)
                if showtime_ids:
                    if schedules.has_paid_bookings(showtime_ids):
                        raise ConflictError("Film memiliki jadwal dengan booking lunas.")
                    schedules.cancel_upcoming_by_movie(movie_id)
                    record_staff_actions(connection, "showtime.cancel", showtime_ids)
                    _cancel_pending_bookings(connection, showtime_ids)
            if movie_repo.deactivate(movie_id):
                record_staff_action(connection, "movie.deactivate", movie_id)

    def list_active(
        self,
        *,
        genre: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Movie]:
        validate_limit(limit)
        validate_offset(offset)
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_active(
                genre=genre, search=search, limit=limit, offset=offset
            )

    def list_filtered(
        self,
        *,
        active_only: bool,
        genre: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Movie]:
        limit = validate_limit(limit)
        offset = validate_offset(offset)
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_filtered(
                active_only=active_only,
                genre=genre,
                search=search,
                limit=limit,
                offset=offset,
            )


class ShowtimeService(ReadService[Showtime]):
    repository_type = ShowtimeRepository
    read_permission = Permission.CATALOG_READ

    def create(
        self,
        movie_id: int,
        studio_id: int,
        starts_at,
        base_price: Decimal | str | int | float,
        ends_at=None,
    ) -> Showtime:
        """Membuat jadwal penayangan film baru dengan validasi bentrok jadwal di studio."""
        validate_future_showtime(starts_at)
        price = validate_base_price(base_price)

        try:
            with self._database.transaction(Permission.CATALOG_WRITE) as connection:
                movie_repo = MovieRepository(connection)

                movie = movie_repo.get_for_scheduling(movie_id)
                if movie is None:
                    raise NotFoundError(f"Film dengan ID {movie_id} tidak ditemukan.")
                if not movie.is_active:
                    raise ConflictError(
                        f"Film '{movie.title}' sedang nonaktif, tidak dapat dijadwalkan."
                    )

                require_active_studio(connection, studio_id)
                validate_future_showtime(starts_at)

                calculated_ends_at = (
                    ends_at
                    if ends_at is not None
                    else starts_at + timedelta(minutes=movie.duration_minutes)
                )
                validate_showtime_range(starts_at, calculated_ends_at)

                showtime = self.repository_type(connection).create(
                    movie_id=movie_id,
                    studio_id=studio_id,
                    starts_at=starts_at,
                    ends_at=calculated_ends_at,
                    base_price=price,
                )
                record_staff_action(connection, "showtime.create", showtime.id)
                return showtime
        except ExclusionViolation as exc:
            raise ConflictError(
                "Jadwal penayangan bentrok dengan jadwal lain di studio yang sama."
            ) from exc
        except IntegrityError as exc:
            if exc.sqlstate == "23P01" or (
                exc.diag and exc.diag.constraint_name == "ex_showtimes_no_overlap"
            ):
                raise ConflictError(
                    "Jadwal penayangan bentrok dengan jadwal lain di studio yang sama."
                ) from exc
            if exc.diag and exc.diag.constraint_name == "ck_showtimes_valid_time_range":
                raise ValidationError(
                    "Waktu selesai penayangan harus setelah waktu mulai."
                ) from exc
            raise

    def cancel(self, showtime_id: int) -> Showtime:
        """Membatalkan jadwal tayang."""
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            repo = self.repository_type(connection)
            showtime = repo.lock(showtime_id)
            if showtime is None:
                raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")
            if showtime.status == ShowtimeStatus.CANCELLED:
                raise ConflictError("Jadwal penayangan sudah dibatalkan sebelumnya.")
            if showtime.status == ShowtimeStatus.COMPLETED:
                raise ConflictError("Jadwal penayangan yang sudah selesai tidak dapat dibatalkan.")
            if repo.has_paid_bookings([showtime_id]):
                raise ConflictError("Jadwal memiliki booking lunas dan tidak dapat dibatalkan.")

            updated = repo.update_status(showtime_id, ShowtimeStatus.CANCELLED)
            if updated is None:
                raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")
            record_staff_action(connection, "showtime.cancel", showtime_id)
            _cancel_pending_bookings(connection, [showtime_id])
            return updated

    def complete(self, showtime_id: int) -> Showtime:
        """Menandai jadwal tayang selesai."""
        with self._database.transaction(Permission.CATALOG_WRITE) as connection:
            repo = self.repository_type(connection)
            showtime = repo.lock(showtime_id)
            if showtime is None:
                raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")
            if showtime.status == ShowtimeStatus.CANCELLED:
                raise ConflictError(
                    "Jadwal penayangan yang sudah dibatalkan tidak dapat diselesaikan."
                )
            if showtime.status == ShowtimeStatus.COMPLETED:
                return showtime
            if showtime.ends_at > datetime.now(UTC):
                raise ConflictError("Jadwal hanya dapat diselesaikan setelah penayangan berakhir.")

            updated = repo.update_status(showtime_id, ShowtimeStatus.COMPLETED)
            if updated is None:
                raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")
            record_staff_action(connection, "showtime.complete", showtime_id)
            return updated

    def list_by_movie(self, movie_id: int, *, active_only: bool = True) -> list[Showtime]:
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_by_movie(movie_id, active_only=active_only)

    def list_by_studio(self, studio_id: int, *, active_only: bool = True) -> list[Showtime]:
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_by_studio(
                studio_id, active_only=active_only
            )

    def list_upcoming(
        self,
        *,
        movie_id: int | None = None,
        studio_id: int | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Showtime]:
        validate_limit(limit)
        validate_offset(offset)
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_upcoming(
                movie_id=movie_id, studio_id=studio_id, limit=limit, offset=offset
            )

    def list_filtered(
        self,
        *,
        upcoming_only: bool,
        movie_id: int | None = None,
        studio_id: int | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Showtime]:
        limit = validate_limit(limit)
        offset = validate_offset(offset)
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            return self.repository_type(connection).list_filtered(
                upcoming_only=upcoming_only,
                movie_id=movie_id,
                studio_id=studio_id,
                limit=limit,
                offset=offset,
            )

    def get_seat_availability(self, showtime_id: int) -> ShowtimeSeatAvailability:
        """Mengambil status ketersediaan seluruh kursi fisik studio pada jadwal tayang."""
        with self._database.transaction(Permission.CATALOG_READ) as connection:
            repo = self.repository_type(connection)
            showtime = repo.get(showtime_id)
            if showtime is None:
                raise NotFoundError(f"Jadwal dengan ID {showtime_id} tidak ditemukan.")

            seats = repo.get_seat_availability(showtime_id)
            total = len(seats)
            reserved = sum(1 for s in seats if s.is_reserved)
            available = total - reserved
            rows = group_seat_availability_by_rows(seats)

            return ShowtimeSeatAvailability(
                showtime=showtime,
                total_seats=total,
                available_seats=available,
                reserved_seats=reserved,
                seats=seats,
                rows=rows,
            )
