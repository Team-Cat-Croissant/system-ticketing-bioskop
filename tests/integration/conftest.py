import os
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg import Connection
from psycopg.conninfo import conninfo_to_dict

from cinema_ticketing.core.config import DATABASE_SCHEMA, Settings
from cinema_ticketing.database.connection import Database

TABLES = {
    "customers",
    "profile",
    "cinemas",
    "studios",
    "seats",
    "movies",
    "showtimes",
    "bookings",
    "tickets",
    "payments",
}


class RollbackDatabase(Database):
    """Service memakai savepoint pada koneksi fixture, tanpa commit data tes."""

    def __init__(self, settings: Settings, connection: Connection) -> None:
        super().__init__(settings)
        self._connection = connection

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        with self._connection.transaction():
            yield self._connection


@pytest.fixture
def database():
    load_dotenv(".env", override=False)
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Atur TEST_DATABASE_URL untuk menjalankan integration test PostgreSQL.")
    settings = Settings(database_url=database_url)
    options = conninfo_to_dict(settings.database_url)
    if not options["dbname"].endswith("_test"):
        pytest.fail("TEST_DATABASE_URL wajib memakai database dengan nama berakhiran _test.")
    application_url = os.getenv("DATABASE_URL")
    if application_url:
        application = conninfo_to_dict(Settings(database_url=application_url).database_url)
        # User/password berbeda tetap bisa mengarah ke database yang sama.
        keys = ("host", "port", "dbname", "service")
        if all(application.get(key) == options.get(key) for key in keys):
            pytest.fail("DATABASE_URL dan TEST_DATABASE_URL harus memakai database berbeda.")
    with psycopg.connect(settings.database_url, autocommit=True, connect_timeout=5) as connection:
        with connection.transaction(force_rollback=True):
            connection.execute(
                "SELECT set_config('search_path', %s, true)",
                (f"{DATABASE_SCHEMA}, pg_temp",),
            )
            tables = {
                row[0]
                for row in connection.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = current_schema()
            """)
            }
            if not TABLES.issubset(tables):
                pytest.fail("Database tes belum dimigrasikan. Jalankan python -m scripts.migrate.")
            yield RollbackDatabase(settings, connection)
