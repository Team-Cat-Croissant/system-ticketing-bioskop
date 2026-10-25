from cinema_ticketing.modules.movies.models import Movie, Showtime
from cinema_ticketing.shared.repository import SQLRepository


class MovieRepository(SQLRepository[Movie]):
    model = Movie
    get_query = """
        SELECT
            movie_id, title, duration_minutes,
            genre, age_rating, is_active,
            created_at
        FROM movies
        WHERE movie_id = %s
    """
    list_query = """
        SELECT
            movie_id, title, duration_minutes,
            genre, age_rating, is_active,
            created_at
        FROM movies
        ORDER BY movie_id
        LIMIT %s OFFSET %s
    """


class ShowtimeRepository(SQLRepository[Showtime]):
    model = Showtime
    get_query = """
        SELECT
            showtime_id, movie_id, studio_id,
            starts_at, ends_at, base_price,
            status, created_at
        FROM showtimes
        WHERE showtime_id = %s
    """
    list_query = """
        SELECT
            showtime_id, movie_id, studio_id,
            starts_at, ends_at, base_price,
            status, created_at
        FROM showtimes
        ORDER BY showtime_id
        LIMIT %s OFFSET %s
    """
