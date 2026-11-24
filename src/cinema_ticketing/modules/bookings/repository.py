"""Repository layer untuk operasi database pemesanan (Booking) dan tiket (Ticket)."""

from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import BookingStatus, TicketStatus
from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.shared.repository import SQLRepository
from cinema_ticketing.shared.validators import validate_pagination

# Kolom-kolom eksplisit tabel bookings untuk konsistensi query dan mapping ke model
BOOKING_COLUMNS = """
    booking_id, customer_id, booking_code,
    status, total_amount, expires_at,
    created_at
"""

# Kolom-kolom eksplisit tabel tickets untuk konsistensi query dan mapping ke model
TICKET_COLUMNS = """
    ticket_id, booking_id, showtime_id,
    seat_id, ticket_price, status,
    issued_at, created_at
"""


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
        """Mengambil data booking berdasarkan kode booking unik."""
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
        """Mengambil daftar pemesanan milik pelanggan tertentu diurutkan dari yang terbaru."""
        validate_pagination(limit, offset)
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

    def list_by_status(
        self, status: BookingStatus, *, limit: int = 100, offset: int = 0
    ) -> list[Booking]:
        """Mengambil daftar pemesanan berdasarkan status booking."""
        validate_pagination(limit, offset)
        return self._fetch_all(
            f"""
            SELECT {BOOKING_COLUMNS}
            FROM bookings
            WHERE status = %s
            ORDER BY booking_id DESC
            LIMIT %s OFFSET %s
            """,
            (status.value, limit, offset),
        )

    def create(
        self,
        customer_id: int | None,
        booking_code: str,
        total_amount: Decimal,
        expires_at: datetime,
        status: BookingStatus = BookingStatus.PENDING,
    ) -> Booking:
        """Membuat record booking baru di database dan mengembalikan model data yang terbentuk."""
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
        """Memperbarui status booking dengan opsi proteksi status saat ini (optimistic lock)."""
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
        """Mengambil daftar booking PENDING yang batas waktu hold-nya telah terlampaui."""
        validate_pagination(limit, 0)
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

    def lock(self, booking_id: int) -> Booking | None:
        return self._fetch_one(self.get_query + " FOR UPDATE", (booking_id,))

    def successful_payment_time(self, booking_id: int) -> datetime | None:
        row = self._connection.execute(
            """
            SELECT COALESCE(paid_at, created_at) FROM payments
            WHERE booking_id = %s AND status = 'SUCCESS'
            """,
            (booking_id,),
        ).fetchone()
        return row[0] if row else None

    def mark_paid(self, booking_id: int) -> Booking | None:
        return self._fetch_one(
            f"""
            UPDATE bookings b SET status = 'PAID', updated_at = NOW()
            WHERE booking_id = %s AND status = 'PENDING' AND EXISTS (
                SELECT 1 FROM payments p
                WHERE p.booking_id = b.booking_id AND p.status = 'SUCCESS'
                  AND p.amount = b.total_amount
            )
            RETURNING {BOOKING_COLUMNS}
            """,
            (booking_id,),
        )

    def cancel_pending_by_showtime(self, showtime_ids: list[int]) -> list[int]:
        """Batalkan reservasi dan tiket yang masih menahan kursi pada jadwal ini."""
        rows = self._connection.execute(
            """
            WITH cancelled AS (
                UPDATE bookings b SET status = 'CANCELLED', updated_at = NOW()
                WHERE b.status = 'PENDING' AND EXISTS (
                    SELECT 1 FROM tickets t
                    WHERE t.booking_id = b.booking_id AND t.showtime_id = ANY(%s)
                )
                RETURNING b.booking_id
            ), released AS (
                UPDATE tickets t SET status = 'CANCELLED', updated_at = NOW()
                FROM cancelled c WHERE t.booking_id = c.booking_id AND t.status = 'RESERVED'
            )
            SELECT booking_id FROM cancelled
            """,
            (showtime_ids,),
        )
        return [booking_id for (booking_id,) in rows]

    def expire_pending(
        self,
        reference_time: datetime,
        *,
        limit: int = 100,
        showtime_id: int | None = None,
        seat_ids: list[int] | None = None,
    ) -> int:
        """Ubah booking dan tiket dalam satu statement, hanya untuk kandidat yang terkunci."""
        validate_pagination(limit, 0)
        scope = ""
        if showtime_id is not None:
            scope = """
                AND EXISTS (
                    SELECT 1 FROM tickets t
                    WHERE t.booking_id = b.booking_id AND t.showtime_id = %s
                      AND t.seat_id = ANY(%s) AND t.status = 'RESERVED'
                )
            """
            selection = (showtime_id, seat_ids, len(seat_ids or ()))
            lock = "FOR UPDATE"
        else:
            selection = (limit,)
            lock = "FOR UPDATE SKIP LOCKED"
        cursor = self._connection.execute(
            f"""
            WITH candidates AS (
                SELECT b.booking_id FROM bookings b
                WHERE b.status = 'PENDING' AND b.expires_at <= %s {scope}
                ORDER BY b.expires_at, b.booking_id
                LIMIT %s {lock}
            ), expired AS (
                UPDATE bookings b SET status = 'EXPIRED', updated_at = NOW()
                FROM candidates c WHERE b.booking_id = c.booking_id
                RETURNING b.booking_id
            ), expired_tickets AS (
                UPDATE tickets t SET status = 'EXPIRED', updated_at = NOW()
                FROM expired e WHERE t.booking_id = e.booking_id
            )
            SELECT count(*) FROM expired
            """,
            (reference_time, *selection),
        )
        return cursor.fetchone()[0]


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
        """Membuat satu lembar record tiket baru di database."""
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
        """Mengambil seluruh lembar tiket yang termasuk dalam satu ID pemesanan."""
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
        """Mengambil seluruh tiket yang terdaftar pada jadwal penayangan tertentu."""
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
        """Memeriksa ID kursi mana saja yang sedang berstatus aktif (RESERVED atau ISSUED)."""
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
        """Memperbarui status seluruh tiket dalam suatu booking secara massal."""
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
