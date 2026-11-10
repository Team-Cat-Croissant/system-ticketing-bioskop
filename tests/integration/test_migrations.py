from pathlib import Path
from uuid import uuid4

import pytest
from psycopg import Error, sql

from cinema_ticketing.database.migrations import apply_migrations

pytestmark = pytest.mark.integration
MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


@pytest.fixture
def migration_database(database):
    # Skema sementara terisolasi; fixture luar me-rollback seluruh isinya.
    with database.transaction() as connection:
        schema = f"migration_{uuid4().hex}"
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        connection.execute("SELECT set_config('search_path', %s, true)", (schema,))
        yield database


def test_migrations_are_repeatable(migration_database) -> None:
    assert apply_migrations(migration_database, MIGRATIONS) == [
        "0001_initial_schema.sql",
        "0002_ticket_studio_guard.sql",
        "0003_pin_trigger_search_path.sql",
        "0004_align_final_erd.sql",
        "0005_payment_amount_guard.sql",
        "0006_payment_guard_update_lock.sql",
    ]
    assert apply_migrations(migration_database, MIGRATIONS) == []
    with migration_database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 6
        assert connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0


def test_failed_migration_rolls_back_all_changes(migration_database, tmp_path) -> None:
    (tmp_path / "0001_valid.sql").write_text("CREATE TABLE first_table (id INTEGER);")
    (tmp_path / "0002_invalid.sql").write_text("INSERT INTO missing_table VALUES (1);")
    with pytest.raises(Error):
        apply_migrations(migration_database, tmp_path)
    with migration_database.transaction() as connection:
        assert connection.execute("SELECT to_regclass('first_table')").fetchone()[0] is None
        assert connection.execute("SELECT to_regclass('schema_migrations')").fetchone()[0] is None


def test_applied_migration_cannot_be_edited(migration_database, tmp_path) -> None:
    script = tmp_path / "0001_example.sql"
    script.write_text("CREATE TABLE example (id INTEGER);")
    apply_migrations(migration_database, tmp_path)
    script.write_text("CREATE TABLE example (id INTEGER, name TEXT);")
    with pytest.raises(ValueError, match="tidak boleh diubah"):
        apply_migrations(migration_database, tmp_path)


def test_migrations_must_be_appended(migration_database, tmp_path) -> None:
    (tmp_path / "0002_example.sql").write_text("CREATE TABLE example (id INTEGER);")
    apply_migrations(migration_database, tmp_path)
    (tmp_path / "0001_before.sql").write_text("SELECT 1;")
    with pytest.raises(ValueError, match="setelah versi terakhir"):
        apply_migrations(migration_database, tmp_path)


@pytest.mark.parametrize("revision", ["0001", "0002"])
def test_adopt_previous_alembic_schema_preserves_data(migration_database, revision) -> None:
    with migration_database.transaction() as connection:
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if path.name[:4] <= revision:
                connection.execute(path.read_text(), prepare=False)
        connection.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)")
        connection.execute("INSERT INTO alembic_version VALUES (%s)", (revision,))
        connection.execute(
            "INSERT INTO customers (name, email) VALUES (%s, %s)", ("Existing", "old@example.com")
        )
    with pytest.raises(ValueError, match="--adopt-alembic"):
        apply_migrations(migration_database, MIGRATIONS)
    executed = apply_migrations(migration_database, MIGRATIONS, adopt_alembic=True)
    assert executed == (
        (["0002_ticket_studio_guard.sql"] if revision == "0001" else [])
        + [
            "0003_pin_trigger_search_path.sql",
            "0004_align_final_erd.sql",
            "0005_payment_amount_guard.sql",
            "0006_payment_guard_update_lock.sql",
        ]
    )
    with migration_database.transaction() as connection:
        assert (
            connection.execute(
                "SELECT username FROM customers WHERE email = %s", ("old@example.com",)
            ).fetchone()[0]
            == "Existing"
        )
    assert apply_migrations(migration_database, MIGRATIONS) == []
