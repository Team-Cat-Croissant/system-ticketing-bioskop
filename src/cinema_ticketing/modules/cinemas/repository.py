from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.shared.repository import SQLRepository

CINEMA_COLUMNS = """
    cinema_id, name, address, city,
    is_active, created_at, updated_at
"""
STUDIO_COLUMNS = """
    studio_id, cinema_id, studio_name, studio_type,
    is_active, created_at, updated_at
"""
SEAT_COLUMNS = """
    seat_id, studio_id, seat_row, seat_number, seat_class,
    is_active, created_at, updated_at
"""


def _validate_pagination(limit: int, offset: int) -> None:
    if not 1 <= limit <= 1000 or offset < 0:
        raise ValueError("Limit harus 1–1000 dan offset tidak boleh negatif.")


class CinemaRepository(SQLRepository[Cinema]):
    model = Cinema
    get_query = f"""
        SELECT {CINEMA_COLUMNS}
        FROM cinemas
        WHERE cinema_id = %s
    """
    list_query = f"""
        SELECT {CINEMA_COLUMNS}
        FROM cinemas
        ORDER BY cinema_id
        LIMIT %s OFFSET %s
    """

    def list_active(
        self, city: str | None = None, *, limit: int = 100, offset: int = 0
    ) -> list[Cinema]:
        _validate_pagination(limit, offset)
        if city is None:
            return self._fetch_all(
                f"""
                SELECT {CINEMA_COLUMNS}
                FROM cinemas
                WHERE is_active
                ORDER BY cinema_id
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            )
        return self._fetch_all(
            f"""
            SELECT {CINEMA_COLUMNS}
            FROM cinemas
            WHERE is_active AND city = %s
            ORDER BY cinema_id
            LIMIT %s OFFSET %s
            """,
            (city, limit, offset),
        )

    def create(self, name: str, address: str, city: str | None = None) -> Cinema:
        cinema = self._fetch_one(
            f"""
            INSERT INTO cinemas (name, address, city)
            VALUES (%s, %s, %s)
            RETURNING {CINEMA_COLUMNS}
            """,
            (name, address, city),
        )
        if cinema is None:
            raise RuntimeError("INSERT cinemas tidak mengembalikan data.")
        return cinema

    def update(
        self,
        cinema_id: int,
        name: str | None = None,
        address: str | None = None,
        city: str | None = None,
    ) -> Cinema | None:
        return self._fetch_one(
            f"""
            UPDATE cinemas
            SET name = COALESCE(%s, name),
                address = COALESCE(%s, address),
                city = COALESCE(%s, city),
                updated_at = NOW()
            WHERE cinema_id = %s AND is_active
            RETURNING {CINEMA_COLUMNS}
            """,
            (name, address, city, cinema_id),
        )

    def deactivate(self, cinema_id: int) -> bool:
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE cinemas
                SET is_active = FALSE, updated_at = NOW()
                WHERE cinema_id = %s AND is_active
                """,
                (cinema_id,),
            )
            return cursor.rowcount > 0


class StudioRepository(SQLRepository[Studio]):
    model = Studio
    get_query = f"""
        SELECT {STUDIO_COLUMNS}
        FROM studios
        WHERE studio_id = %s
    """
    list_query = f"""
        SELECT {STUDIO_COLUMNS}
        FROM studios
        ORDER BY studio_id
        LIMIT %s OFFSET %s
    """

    def list_by_cinema(self, cinema_id: int, active_only: bool = True) -> list[Studio]:
        condition = "AND is_active" if active_only else ""
        return self._fetch_all(
            f"""
            SELECT {STUDIO_COLUMNS}
            FROM studios
            WHERE cinema_id = %s {condition}
            ORDER BY studio_id
            """,
            (cinema_id,),
        )

    def create(self, cinema_id: int, studio_name: str, studio_type: str = "REGULAR") -> Studio:
        studio = self._fetch_one(
            f"""
            INSERT INTO studios (cinema_id, studio_name, studio_type)
            VALUES (%s, %s, %s)
            RETURNING {STUDIO_COLUMNS}
            """,
            (cinema_id, studio_name, studio_type),
        )
        if studio is None:
            raise RuntimeError("INSERT studios tidak mengembalikan data.")
        return studio

    def update(
        self,
        studio_id: int,
        studio_name: str | None = None,
        studio_type: str | None = None,
    ) -> Studio | None:
        return self._fetch_one(
            f"""
            UPDATE studios
            SET studio_name = COALESCE(%s, studio_name),
                studio_type = COALESCE(%s, studio_type),
                updated_at = NOW()
            WHERE studio_id = %s AND is_active
            RETURNING {STUDIO_COLUMNS}
            """,
            (studio_name, studio_type, studio_id),
        )

    def deactivate(self, studio_id: int) -> bool:
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE studios
                SET is_active = FALSE, updated_at = NOW()
                WHERE studio_id = %s AND is_active
                """,
                (studio_id,),
            )
            return cursor.rowcount > 0

    def deactivate_by_cinema(self, cinema_id: int) -> int:
        """Nonaktifkan seluruh studio bioskop untuk cascade soft delete."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE studios
                SET is_active = FALSE, updated_at = NOW()
                WHERE cinema_id = %s AND is_active
                """,
                (cinema_id,),
            )
            return cursor.rowcount


class SeatRepository(SQLRepository[Seat]):
    model = Seat
    get_query = f"""
        SELECT {SEAT_COLUMNS}
        FROM seats
        WHERE seat_id = %s
    """
    list_query = f"""
        SELECT {SEAT_COLUMNS}
        FROM seats
        ORDER BY seat_id
        LIMIT %s OFFSET %s
    """

    def get_many(self, seat_ids: list[int]) -> list[Seat]:
        """Ambil data banyak kursi sekaligus berdasarkan daftar primary key seat_id."""
        if not seat_ids:
            return []
        return self._fetch_all(
            f"""
            SELECT {SEAT_COLUMNS}
            FROM seats
            WHERE seat_id = ANY(%s)
            """,
            (seat_ids,),
        )

    def list_by_studio(self, studio_id: int, active_only: bool = True) -> list[Seat]:
        condition = "AND is_active" if active_only else ""
        return self._fetch_all(
            f"""
            SELECT {SEAT_COLUMNS}
            FROM seats
            WHERE studio_id = %s {condition}
            ORDER BY seat_row, seat_number
            """,
            (studio_id,),
        )

    def create(
        self, studio_id: int, seat_row: str, seat_number: int, seat_class: str = "REGULAR"
    ) -> Seat:
        seat = self._fetch_one(
            f"""
            INSERT INTO seats (studio_id, seat_row, seat_number, seat_class)
            VALUES (%s, %s, %s, %s)
            RETURNING {SEAT_COLUMNS}
            """,
            (studio_id, seat_row, seat_number, seat_class),
        )
        if seat is None:
            raise RuntimeError("INSERT seats tidak mengembalikan data.")
        return seat

    def batch_create(self, studio_id: int, seats: list[tuple[str, int, str]]) -> list[Seat]:
        """INSERT banyak kursi fisik satu statement; hasil terurut baris lalu nomor."""
        if not seats:
            return []
        # Placeholder dirakit per jumlah baris; nilai tetap dikirim sebagai parameter.
        placeholders = ", ".join(["(%s, %s, %s, %s)"] * len(seats))
        parameters = tuple(
            value
            for seat_row, seat_number, seat_class in seats
            for value in (studio_id, seat_row, seat_number, seat_class)
        )
        created = self._fetch_all(
            f"""
            INSERT INTO seats (studio_id, seat_row, seat_number, seat_class)
            VALUES {placeholders}
            RETURNING {SEAT_COLUMNS}
            """,
            parameters,
        )
        return sorted(created, key=lambda seat: (seat.seat_row, seat.seat_number))

    def deactivate(self, seat_id: int) -> bool:
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE seats
                SET is_active = FALSE, updated_at = NOW()
                WHERE seat_id = %s AND is_active
                """,
                (seat_id,),
            )
            return cursor.rowcount > 0

    def deactivate_by_studio(self, studio_id: int) -> int:
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE seats
                SET is_active = FALSE, updated_at = NOW()
                WHERE studio_id = %s AND is_active
                """,
                (studio_id,),
            )
            return cursor.rowcount

    def deactivate_by_cinema(self, cinema_id: int) -> int:
        """Nonaktifkan seluruh kursi milik studio pada bioskop tersebut."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE seats
                SET is_active = FALSE, updated_at = NOW()
                WHERE is_active AND studio_id IN (
                    SELECT studio_id FROM studios WHERE cinema_id = %s
                )
                """,
                (cinema_id,),
            )
            return cursor.rowcount
