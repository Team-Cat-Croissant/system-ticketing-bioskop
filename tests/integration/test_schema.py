import pytest

from cinema_ticketing.core.config import DATABASE_SCHEMA
from cinema_ticketing.database.connection import Database

pytestmark = pytest.mark.integration


def test_real_connection_uses_required_schema(database) -> None:
    # Gunakan implementasi koneksi produksi, bukan subclass savepoint fixture.
    with Database(database._settings).transaction() as connection:
        assert connection.execute("SELECT current_schema()").fetchone()[0] == DATABASE_SCHEMA
        assert "public" not in connection.execute("SHOW search_path").fetchone()[0]
        resolved_schema = connection.execute("""
            SELECT n.nspname
            FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            WHERE c.oid = to_regclass('customers')
        """).fetchone()[0]
        assert resolved_schema == DATABASE_SCHEMA
