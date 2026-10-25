from cinema_ticketing.modules.movies.models import Movie, Showtime
from cinema_ticketing.shared.repository import SQLRepository


class MovieRepository(SQLRepository[Movie]):
    model = Movie
    get_query = """
        SELECT
            id, title, synopsis, duration_minutes,
            age_rating, is_active, created_at, updated_at
        FROM movies
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, title, synopsis, duration_minutes,
            age_rating, is_active, created_at, updated_at
        FROM movies
        ORDER BY id
        LIMIT %s OFFSET %s
    """


class ShowtimeRepository(SQLRepository[Showtime]):
    model = Showtime
    get_query = """
        SELECT
            id, movie_id, studio_id, starts_at,
            ends_at, base_price, is_active, created_at,
            updated_at
        FROM showtimes
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, movie_id, studio_id, starts_at,
            ends_at, base_price, is_active, created_at,
            updated_at
        FROM showtimes
        ORDER BY id
        LIMIT %s OFFSET %s
    """
