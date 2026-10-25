from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.shared.repository import SQLRepository


class BookingRepository(SQLRepository[Booking]):
    model = Booking
    get_query = """
        SELECT
            id, code, customer_id, status,
            total_amount, expires_at, created_at, updated_at
        FROM bookings
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, code, customer_id, status,
            total_amount, expires_at, created_at, updated_at
        FROM bookings
        ORDER BY id
        LIMIT %s OFFSET %s
    """


class TicketRepository(SQLRepository[Ticket]):
    model = Ticket
    get_query = """
        SELECT
            id, booking_id, showtime_id, seat_id,
            price, status, created_at, updated_at
        FROM tickets
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, booking_id, showtime_id, seat_id,
            price, status, created_at, updated_at
        FROM tickets
        ORDER BY id
        LIMIT %s OFFSET %s
    """
