from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.shared.repository import SQLRepository


class BookingRepository(SQLRepository[Booking]):
    model = Booking
    get_query = """
        SELECT
            booking_id, customer_id, booking_code,
            status, total_amount, expires_at,
            created_at
        FROM bookings
        WHERE booking_id = %s
    """
    list_query = """
        SELECT
            booking_id, customer_id, booking_code,
            status, total_amount, expires_at,
            created_at
        FROM bookings
        ORDER BY booking_id
        LIMIT %s OFFSET %s
    """


class TicketRepository(SQLRepository[Ticket]):
    model = Ticket
    get_query = """
        SELECT
            ticket_id, booking_id, showtime_id,
            seat_id, ticket_price, status,
            issued_at, created_at
        FROM tickets
        WHERE ticket_id = %s
    """
    list_query = """
        SELECT
            ticket_id, booking_id, showtime_id,
            seat_id, ticket_price, status,
            issued_at, created_at
        FROM tickets
        ORDER BY ticket_id
        LIMIT %s OFFSET %s
    """
