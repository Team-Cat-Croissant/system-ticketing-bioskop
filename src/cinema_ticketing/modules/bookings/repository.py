from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.shared.repository import SQLAlchemyRepository


class BookingRepository(SQLAlchemyRepository[Booking]):
    model = Booking


class TicketRepository(SQLAlchemyRepository[Ticket]):
    model = Ticket
