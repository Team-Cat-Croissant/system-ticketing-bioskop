from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.shared.repository import SQLRepository


class CinemaRepository(SQLRepository[Cinema]):
    model = Cinema
    get_query = """
        SELECT
            cinema_id, name, address,
            city
        FROM cinemas
        WHERE cinema_id = %s
    """
    list_query = """
        SELECT
            cinema_id, name, address,
            city
        FROM cinemas
        ORDER BY cinema_id
        LIMIT %s OFFSET %s
    """


class StudioRepository(SQLRepository[Studio]):
    model = Studio
    get_query = """
        SELECT
            studio_id, cinema_id, studio_name,
            studio_type
        FROM studios
        WHERE studio_id = %s
    """
    list_query = """
        SELECT
            studio_id, cinema_id, studio_name,
            studio_type
        FROM studios
        ORDER BY studio_id
        LIMIT %s OFFSET %s
    """


class SeatRepository(SQLRepository[Seat]):
    model = Seat
    get_query = """
        SELECT
            seat_id, studio_id, seat_row,
            seat_number, seat_class
        FROM seats
        WHERE seat_id = %s
    """
    list_query = """
        SELECT
            seat_id, studio_id, seat_row,
            seat_number, seat_class
        FROM seats
        ORDER BY seat_id
        LIMIT %s OFFSET %s
    """
