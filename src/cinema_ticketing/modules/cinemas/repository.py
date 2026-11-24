from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.shared.repository import SQLRepository
from cinema_ticketing.shared.validators import validate_pagination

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

    def lock(self, cinema_id: int, *, shared: bool = False) -> Cinema | None:
        clause = " FOR SHARE" if shared else " FOR UPDATE"
        return self._fetch_one(self.get_query + clause, (cinema_id,))

    def list_active(
        self, city: str | None = None, *, limit: int = 100, offset: int = 0
    ) -> list[Cinema]:
        return self.list_filtered(city, active_only=True, limit=limit, offset=offset)

    def list_filtered(
        self, city: str | None, *, active_only: bool, limit: int, offset: int
    ) -> list[Cinema]:
        validate_pagination(limit, offset)
        return self._fetch_all(
            f"""
            SELECT {CINEMA_COLUMNS}
            FROM cinemas
            WHERE (NOT %s OR is_active) AND (%s::text IS NULL OR city = %s)
            ORDER BY cinema_id
            LIMIT %s OFFSET %s
            """,
            (active_only, city, city, limit, offset),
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

    def lock(self, studio_id: int, *, shared: bool = False) -> Studio | None:
        clause = " FOR SHARE" if shared else " FOR UPDATE"
        return self._fetch_one(self.get_query + clause, (studio_id,))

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

    def lock(self, seat_id: int) -> Seat | None:
        return self._fetch_one(self.get_query + " FOR UPDATE", (seat_id,))

    def get_many(self, seat_ids: list[int], *, shared: bool = False) -> list[Seat]:
        if not seat_ids:
            return []
        clause = "FOR SHARE" if shared else ""
        return self._fetch_all(
            f"""
            SELECT {SEAT_COLUMNS}
            FROM seats
            WHERE seat_id = ANY(%s)
            ORDER BY seat_id {clause}
            """,
            (seat_ids,),
        )

    def has_live_bookings(
        self,
        *,
        cinema_id: int | None = None,
        studio_id: int | None = None,
        seat_id: int | None = None,
    ) -> bool:
        return self._connection.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM tickets t
                JOIN bookings b USING (booking_id)
                JOIN showtimes sh USING (showtime_id)
                JOIN studios st ON st.studio_id = sh.studio_id
                WHERE sh.status = 'SCHEDULED' AND sh.ends_at > statement_timestamp()
                  AND ((b.status = 'PAID' AND t.status = 'ISSUED')
                       OR (b.status = 'PENDING' AND t.status = 'RESERVED'
                           AND b.expires_at > statement_timestamp()))
                  AND (%s::bigint IS NULL OR st.cinema_id = %s)
                  AND (%s::bigint IS NULL OR sh.studio_id = %s)
                  AND (%s::bigint IS NULL OR t.seat_id = %s)
            )
            """,
            (cinema_id, cinema_id, studio_id, studio_id, seat_id, seat_id),
        ).fetchone()[0]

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
