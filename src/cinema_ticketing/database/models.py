"""Registry seluruh model. Impor sebelum memakai mapper atau metadata Alembic."""

from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.modules.customers.models import Customer, Profile
from cinema_ticketing.modules.movies.models import Movie, Showtime
from cinema_ticketing.modules.payments.models import Payment

__all__ = [
    "Booking",
    "Cinema",
    "Customer",
    "Movie",
    "Payment",
    "Profile",
    "Seat",
    "Showtime",
    "Studio",
    "Ticket",
]
