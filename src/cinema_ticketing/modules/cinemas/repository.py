from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.shared.repository import SQLRepository


class CinemaRepository(SQLRepository[Cinema]):
    model = Cinema
    get_query = """
        SELECT
            id, name, address, is_active,
            created_at, updated_at
        FROM cinemas
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, name, address, is_active,
            created_at, updated_at
        FROM cinemas
        ORDER BY id
        LIMIT %s OFFSET %s
    """


class StudioRepository(SQLRepository[Studio]):
    model = Studio
    get_query = """
        SELECT
            id, cinema_id, name, is_active,
            created_at, updated_at
        FROM studios
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, cinema_id, name, is_active,
            created_at, updated_at
        FROM studios
        ORDER BY id
        LIMIT %s OFFSET %s
    """


class SeatRepository(SQLRepository[Seat]):
    model = Seat
    get_query = """
        SELECT
            id, studio_id, seat_row, seat_number,
            is_active, created_at, updated_at
        FROM seats
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, studio_id, seat_row, seat_number,
            is_active, created_at, updated_at
        FROM seats
        ORDER BY id
        LIMIT %s OFFSET %s
    """
