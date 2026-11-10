"""Data dummy termasuk payment/reporting; seluruh insert di-commit atau rollback bersama."""

from pathlib import Path

from cinema_ticketing.cli.output import print_json
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database

DUMMY_SQL = Path(__file__).resolve().parents[1] / "sql" / "dummy_data.sql"


def seed_dummy(database: Database) -> dict[str, int]:
    with database.transaction() as connection:
        connection.execute(DUMMY_SQL.read_text(), prepare=False)
        row = connection.execute("""
            SELECT
                (SELECT count(*) FROM customers WHERE username LIKE 'dummy\\_%' ESCAPE '\\'),
                (SELECT count(*) FROM profile p JOIN customers c USING (customer_id)
                 WHERE c.username LIKE 'dummy\\_%' ESCAPE '\\'),
                (SELECT count(*) FROM cinemas WHERE name LIKE '[DUMMY] %'),
                (SELECT count(*) FROM studios s JOIN cinemas c USING (cinema_id)
                 WHERE c.name LIKE '[DUMMY] %'),
                (SELECT count(*) FROM seats s JOIN studios st USING (studio_id)
                 JOIN cinemas c USING (cinema_id) WHERE c.name LIKE '[DUMMY] %'),
                (SELECT count(*) FROM movies WHERE title LIKE '[DUMMY] %'),
                (SELECT count(*) FROM showtimes sh JOIN studios st USING (studio_id)
                 JOIN cinemas c USING (cinema_id) WHERE c.name LIKE '[DUMMY] %'),
                (SELECT count(*) FROM bookings WHERE booking_code LIKE 'DUMMY-BK-%'),
                (SELECT count(*) FROM tickets t JOIN bookings b USING (booking_id)
                 WHERE b.booking_code LIKE 'DUMMY-BK-%'),
                (SELECT count(*) FROM payments p JOIN bookings b USING (booking_id)
                 WHERE b.booking_code LIKE 'DUMMY-BK-%')
        """).fetchone()
        names = (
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
        )
        return dict(zip(names, row, strict=True))


def main() -> None:
    summary = seed_dummy(Database(Settings.from_env()))
    print("Data dummy tersimpan pada schema system_ticketing_bioskop:")
    print_json(summary)


if __name__ == "__main__":
    main()
