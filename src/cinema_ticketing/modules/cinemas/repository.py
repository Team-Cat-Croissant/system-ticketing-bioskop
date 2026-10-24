from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.shared.repository import SQLAlchemyRepository


class CinemaRepository(SQLAlchemyRepository[Cinema]):
    model = Cinema


class StudioRepository(SQLAlchemyRepository[Studio]):
    model = Studio


class SeatRepository(SQLAlchemyRepository[Seat]):
    model = Seat
