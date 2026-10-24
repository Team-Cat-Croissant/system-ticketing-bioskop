from cinema_ticketing.modules.movies.models import Movie, Showtime
from cinema_ticketing.shared.repository import SQLAlchemyRepository


class MovieRepository(SQLAlchemyRepository[Movie]):
    model = Movie


class ShowtimeRepository(SQLAlchemyRepository[Showtime]):
    model = Showtime
