from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.shared.repository import SQLRepository

CINEMA_COLUMNS = """
    cinema_id, name, address, city,
    is_active, created_at, updated_at
"""
STUDIO_COLUMNS = """
    studio_id, cinema_id, studio_name, studio_type,
    is_active, created_at, updated_at
"""
SEAT_COLUMNS = """
    seat_id, studio_id, seat_row, seat_number, seat_class,
    is_active, created_at, updated_at
"""


class CinemaRepository(SQLRepository[Cinema]):
    model = Cinema
    get_query = f"""
        SELECT {CINEMA_COLUMNS}
        FROM cinemas
        WHERE cinema_id = %s
    """
    list_query = f"""
        SELECT {CINEMA_COLUMNS}
        FROM cinemas
        ORDER BY cinema_id
        LIMIT %s OFFSET %s
    """


class StudioRepository(SQLRepository[Studio]):
    model = Studio
    get_query = f"""
        SELECT {STUDIO_COLUMNS}
        FROM studios
        WHERE studio_id = %s
    """
    list_query = f"""
        SELECT {STUDIO_COLUMNS}
        FROM studios
        ORDER BY studio_id
        LIMIT %s OFFSET %s
    """


class SeatRepository(SQLRepository[Seat]):
    model = Seat
    get_query = f"""
        SELECT {SEAT_COLUMNS}
        FROM seats
        WHERE seat_id = %s
    """
    list_query = f"""
        SELECT {SEAT_COLUMNS}
        FROM seats
        ORDER BY seat_id
        LIMIT %s OFFSET %s
    """
