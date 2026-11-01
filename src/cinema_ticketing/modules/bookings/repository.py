from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import BookingStatus, TicketStatus
from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.shared.repository import SQLRepository

BOOKING_COLUMNS = """
    booking_id, customer_id, booking_code,
    status, total_amount, expires_at,
    created_at
"""

TICKET_COLUMNS = """
    ticket_id, booking_id, showtime_id,
    seat_id, ticket_price, status,
    issued_at, created_at
"""


def _validate_pagination(limit: int, offset: int) -> None:
    if not 1 <= limit <= 1000 or offset < 0:
        raise ValueError("Limit harus 1–1000 dan offset tidak boleh negatif.")


class BookingRepository(SQLRepository[Booking]):
    model = Booking
    get_query = f"""
        SELECT {BOOKING_COLUMNS}
        FROM bookings
        WHERE booking_id = %s
    """
    list_query = f"""
        SELECT {BOOKING_COLUMNS}
        FROM bookings
        ORDER BY booking_id
        LIMIT %s OFFSET %s
    """

    def get_by_code(self, booking_code: str) -> Booking | None:
        return self._fetch_one(
            f"""
            SELECT {BOOKING_COLUMNS}
            FROM bookings
            WHERE booking_code = %s
            """,
            (booking_code,),
        )

    def list_by_customer(
        self, customer_id: int, *, limit: int = 100, offset: int = 0
    ) -> list[Booking]:
        _validate_pagination(limit, offset)
        return self._fetch_all(
            f"""
            SELECT {BOOKING_COLUMNS}
            FROM bookings
            WHERE customer_id = %s
            ORDER BY booking_id DESC
            LIMIT %s OFFSET %s
            """,
            (customer_id, limit, offset),
        )

    def create(
        self,
        customer_id: int,
        booking_code: str,
        total_amount: Decimal,
        expires_at: datetime,
        status: BookingStatus = BookingStatus.PENDING,
    ) -> Booking:
        booking = self._fetch_one(
            f"""
            INSERT INTO bookings (customer_id, booking_code, total_amount, expires_at, status)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING {BOOKING_COLUMNS}
            """,
            (customer_id, booking_code, total_amount, expires_at, status.value),
        )
        if booking is None:
            raise RuntimeError("INSERT bookings tidak mengembalikan data.")
        return booking

    def update_status(
        self,
        booking_id: int,
        new_status: BookingStatus,
        expected_status: BookingStatus | None = None,
    ) -> Booking | None:
        if expected_status is not None:
            return self._fetch_one(
                f"""
                UPDATE bookings
                SET status = %s, updated_at = NOW()
                WHERE booking_id = %s AND status = %s
                RETURNING {BOOKING_COLUMNS}
                """,
                (new_status.value, booking_id, expected_status.value),
            )
        return self._fetch_one(
            f"""
            UPDATE bookings
            SET status = %s, updated_at = NOW()
            WHERE booking_id = %s
            RETURNING {BOOKING_COLUMNS}
            """,
            (new_status.value, booking_id),
        )

    def list_expired_pending(self, reference_time: datetime, *, limit: int = 100) -> list[Booking]:
        _validate_pagination(limit, 0)
        return self._fetch_all(
            f"""
            SELECT {BOOKING_COLUMNS}
            FROM bookings
            WHERE status = %s AND expires_at <= %s
            ORDER BY expires_at ASC
            LIMIT %s
            """,
            (BookingStatus.PENDING.value, reference_time, limit),
        )


class TicketRepository(SQLRepository[Ticket]):
    model = Ticket
    get_query = f"""
        SELECT {TICKET_COLUMNS}
        FROM tickets
        WHERE ticket_id = %s
    """
    list_query = f"""
        SELECT {TICKET_COLUMNS}
        FROM tickets
        ORDER BY ticket_id
        LIMIT %s OFFSET %s
    """

    def create(
        self,
        booking_id: int,
        showtime_id: int,
        seat_id: int,
        ticket_price: Decimal,
        status: TicketStatus = TicketStatus.RESERVED,
    ) -> Ticket:
        ticket = self._fetch_one(
            f"""
            INSERT INTO tickets (booking_id, showtime_id, seat_id, ticket_price, status)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING {TICKET_COLUMNS}
            """,
            (booking_id, showtime_id, seat_id, ticket_price, status.value),
        )
        if ticket is None:
            raise RuntimeError("INSERT tickets tidak mengembalikan data.")
        return ticket

    def batch_create(
        self,
        booking_id: int,
        showtime_id: int,
        seat_prices: list[tuple[int, Decimal]],
        status: TicketStatus = TicketStatus.RESERVED,
    ) -> list[Ticket]:
        """INSERT banyak tiket dalam satu statement SQL multi-row (1 database round-trip)."""
        if not seat_prices:
            return []
        placeholders = ", ".join(["(%s, %s, %s, %s, %s)"] * len(seat_prices))
        parameters = tuple(
            value
            for seat_id, price in seat_prices
            for value in (booking_id, showtime_id, seat_id, price, status.value)
        )
        return self._fetch_all(
            f"""
            INSERT INTO tickets (booking_id, showtime_id, seat_id, ticket_price, status)
            VALUES {placeholders}
            RETURNING {TICKET_COLUMNS}
            """,
            parameters,
        )

    def list_by_booking(self, booking_id: int) -> list[Ticket]:
        return self._fetch_all(
            f"""
            SELECT {TICKET_COLUMNS}
            FROM tickets
            WHERE booking_id = %s
            ORDER BY ticket_id ASC
            """,
            (booking_id,),
        )

    def list_by_showtime(self, showtime_id: int) -> list[Ticket]:
        return self._fetch_all(
            f"""
            SELECT {TICKET_COLUMNS}
            FROM tickets
            WHERE showtime_id = %s
            ORDER BY ticket_id ASC
            """,
            (showtime_id,),
        )

    def get_active_seat_ids(self, showtime_id: int, seat_ids: list[int]) -> set[int]:
        if not seat_ids:
            return set()
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT seat_id
                FROM tickets
                WHERE showtime_id = %s
                  AND seat_id = ANY(%s)
                  AND status IN ('RESERVED', 'ISSUED')
                """,
                (showtime_id, seat_ids),
            )
            return {row[0] for row in cursor.fetchall()}

    def update_status_by_booking(
        self,
        booking_id: int,
        new_status: TicketStatus,
        *,
        issued_at: datetime | None = None,
    ) -> int:
        with self._connection.cursor() as cursor:
            if issued_at is not None:
                cursor.execute(
                    """
                    UPDATE tickets
                    SET status = %s, issued_at = %s, updated_at = NOW()
                    WHERE booking_id = %s
                    """,
                    (new_status.value, issued_at, booking_id),
                )
            else:
                cursor.execute(
                    """
                    UPDATE tickets
                    SET status = %s, updated_at = NOW()
                    WHERE booking_id = %s
                    """,
                    (new_status.value, booking_id),
                )
            return cursor.rowcount
