"""Repository domain film dan jadwal tayang dengan query SQL eksplisit."""

from datetime import UTC, datetime
from decimal import Decimal

from psycopg.rows import class_row

from cinema_ticketing.core.enums import ShowtimeStatus
from cinema_ticketing.modules.movies.models import Movie, SeatAvailability, Showtime
from cinema_ticketing.shared.repository import SQLRepository


class MovieRepository(SQLRepository[Movie]):
    model = Movie
    get_query = """
        SELECT
            movie_id, title, duration_minutes,
            genre, age_rating, is_active,
            created_at, updated_at
        FROM movies
        WHERE movie_id = %s
    """
    list_query = """
        SELECT
            movie_id, title, duration_minutes,
            genre, age_rating, is_active,
            created_at, updated_at
        FROM movies
        ORDER BY movie_id
        LIMIT %s OFFSET %s
    """

    def list_active(
        self,
        *,
        genre: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Movie]:
        clauses = ["is_active = TRUE"]
        params: list[object] = []

        if genre is not None:
            clauses.append("LOWER(genre) = LOWER(%s)")
            params.append(genre)
        if search is not None:
            clauses.append("title ILIKE %s")
            params.append(f"%{search}%")

        params.extend([limit, offset])
        query = f"""
            SELECT
                movie_id, title, duration_minutes,
                genre, age_rating, is_active,
                created_at, updated_at
            FROM movies
            WHERE {" AND ".join(clauses)}
            ORDER BY movie_id
            LIMIT %s OFFSET %s
        """
        return self._fetch_all(query, tuple(params))

    def create(
        self,
        title: str,
        duration_minutes: int,
        genre: str | None = None,
        age_rating: str = "SU",
    ) -> Movie:
        query = """
            INSERT INTO movies (title, duration_minutes, genre, age_rating)
            VALUES (%s, %s, %s, %s)
            RETURNING
                movie_id, title, duration_minutes,
                genre, age_rating, is_active,
                created_at, updated_at
        """
        created = self._fetch_one(query, (title, duration_minutes, genre, age_rating))
        if created is None:
            raise RuntimeError("INSERT movie tidak mengembalikan data.")
        return created

    def update(
        self,
        movie_id: int,
        *,
        title: str | None = None,
        duration_minutes: int | None = None,
        genre: str | None = None,
        age_rating: str | None = None,
    ) -> Movie | None:
        updates: list[str] = ["updated_at = NOW()"]
        params: list[object] = []

        if title is not None:
            updates.append("title = %s")
            params.append(title)
        if duration_minutes is not None:
            updates.append("duration_minutes = %s")
            params.append(duration_minutes)
        if genre is not None:
            updates.append("genre = %s")
            params.append(genre)
        if age_rating is not None:
            updates.append("age_rating = %s")
            params.append(age_rating)

        params.append(movie_id)
        query = f"""
            UPDATE movies
            SET {", ".join(updates)}
            WHERE movie_id = %s
            RETURNING
                movie_id, title, duration_minutes,
                genre, age_rating, is_active,
                created_at, updated_at
        """
        return self._fetch_one(query, tuple(params))

    def deactivate(self, movie_id: int) -> bool:
        query = """
            UPDATE movies
            SET is_active = FALSE, updated_at = NOW()
            WHERE movie_id = %s AND is_active = TRUE
            RETURNING movie_id
        """
        with self._connection.cursor() as cursor:
            cursor.execute(query, (movie_id,))
            return cursor.fetchone() is not None


class ShowtimeRepository(SQLRepository[Showtime]):
    model = Showtime
    get_query = """
        SELECT
            showtime_id, movie_id, studio_id,
            starts_at, ends_at, base_price,
            status, is_active, created_at, updated_at
        FROM showtimes
        WHERE showtime_id = %s
    """
    list_query = """
        SELECT
            showtime_id, movie_id, studio_id,
            starts_at, ends_at, base_price,
            status, is_active, created_at, updated_at
        FROM showtimes
        ORDER BY showtime_id
        LIMIT %s OFFSET %s
    """

    def create(
        self,
        movie_id: int,
        studio_id: int,
        starts_at: datetime,
        ends_at: datetime,
        base_price: Decimal,
        status: ShowtimeStatus = ShowtimeStatus.SCHEDULED,
    ) -> Showtime:
        query = """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price, status)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING
                showtime_id, movie_id, studio_id,
                starts_at, ends_at, base_price,
                status, is_active, created_at, updated_at
        """
        created = self._fetch_one(
            query,
            (movie_id, studio_id, starts_at, ends_at, base_price, status.value),
        )
        if created is None:
            raise RuntimeError("INSERT showtime tidak mengembalikan data.")
        return created

    def list_by_movie(self, movie_id: int, *, active_only: bool = True) -> list[Showtime]:
        clause = "AND status <> 'CANCELLED'" if active_only else ""
        query = f"""
            SELECT
                showtime_id, movie_id, studio_id,
                starts_at, ends_at, base_price,
                status, is_active, created_at, updated_at
            FROM showtimes
            WHERE movie_id = %s {clause}
            ORDER BY starts_at
        """
        return self._fetch_all(query, (movie_id,))

    def list_by_studio(self, studio_id: int, *, active_only: bool = True) -> list[Showtime]:
        clause = "AND status <> 'CANCELLED'" if active_only else ""
        query = f"""
            SELECT
                showtime_id, movie_id, studio_id,
                starts_at, ends_at, base_price,
                status, is_active, created_at, updated_at
            FROM showtimes
            WHERE studio_id = %s {clause}
            ORDER BY starts_at
        """
        return self._fetch_all(query, (studio_id,))

    def list_upcoming(
        self,
        *,
        movie_id: int | None = None,
        studio_id: int | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Showtime]:
        clauses = ["status = 'SCHEDULED'", "starts_at > %s"]
        params: list[object] = [datetime.now(UTC)]

        if movie_id is not None:
            clauses.append("movie_id = %s")
            params.append(movie_id)
        if studio_id is not None:
            clauses.append("studio_id = %s")
            params.append(studio_id)

        params.extend([limit, offset])
        query = f"""
            SELECT
                showtime_id, movie_id, studio_id,
                starts_at, ends_at, base_price,
                status, is_active, created_at, updated_at
            FROM showtimes
            WHERE {" AND ".join(clauses)}
            ORDER BY starts_at
            LIMIT %s OFFSET %s
        """
        return self._fetch_all(query, tuple(params))

    def update_status(self, showtime_id: int, status: ShowtimeStatus) -> Showtime | None:
        query = """
            UPDATE showtimes
            SET status = %s,
                is_active = (%s <> 'CANCELLED'),
                updated_at = NOW()
            WHERE showtime_id = %s
            RETURNING
                showtime_id, movie_id, studio_id,
                starts_at, ends_at, base_price,
                status, is_active, created_at, updated_at
        """
        return self._fetch_one(query, (status.value, status.value, showtime_id))

    def cancel_upcoming_by_movie(self, movie_id: int) -> int:
        query = """
            UPDATE showtimes
            SET status = 'CANCELLED',
                is_active = FALSE,
                updated_at = NOW()
            WHERE movie_id = %s
              AND status = 'SCHEDULED'
              AND starts_at > NOW()
        """
        with self._connection.cursor() as cursor:
            cursor.execute(query, (movie_id,))
            return cursor.rowcount

    def get_seat_availability(self, showtime_id: int) -> list[SeatAvailability]:
        query = """
            SELECT
                s.seat_id,
                s.studio_id,
                s.seat_row,
                s.seat_number,
                s.seat_class,
                CASE
                    WHEN t.ticket_id IS NOT NULL THEN TRUE
                    ELSE FALSE
                END AS is_reserved
            FROM showtimes sh
            JOIN seats s ON s.studio_id = sh.studio_id AND s.is_active = TRUE
            LEFT JOIN tickets t
                ON t.showtime_id = sh.showtime_id
                AND t.seat_id = s.seat_id
                AND t.status IN ('RESERVED', 'ISSUED')
            WHERE sh.showtime_id = %s
            ORDER BY s.seat_row, s.seat_number
        """
        with self._connection.cursor(row_factory=class_row(SeatAvailability)) as cursor:
            cursor.execute(query, (showtime_id,))
            return cursor.fetchall()
