"""Seed SQL minimal dan idempotent; jalankan setelah python -m scripts.migrate."""

from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database


def seed(database: Database) -> None:
    with database.transaction() as connection:
        # Serialisasi seed agar SELECT + INSERT data demo tanpa unique name tetap aman.
        connection.execute("SELECT pg_advisory_xact_lock(72418392)")
        connection.execute("""
            INSERT INTO customers (username, email)
            VALUES ('demo', 'demo@example.com')
            ON CONFLICT (email) DO NOTHING
        """)
        row = connection.execute(
            "SELECT cinema_id FROM cinemas WHERE name = %s ORDER BY cinema_id LIMIT 1",
            ("Cinema Demo",),
        ).fetchone()
        if row is None:
            row = connection.execute(
                "INSERT INTO cinemas (name, address) VALUES (%s, %s) RETURNING cinema_id",
                ("Cinema Demo", "Jl. Kampus No. 1"),
            ).fetchone()
        cinema_id = row[0]
        studio_id = connection.execute(
            """
            INSERT INTO studios (cinema_id, studio_name)
            VALUES (%s, %s)
            ON CONFLICT (cinema_id, studio_name) DO UPDATE SET studio_name = EXCLUDED.studio_name
            RETURNING studio_id
            """,
            (cinema_id, "Studio 1"),
        ).fetchone()[0]
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO seats (studio_id, seat_row, seat_number)
                VALUES (%s, %s, %s)
                ON CONFLICT (studio_id, seat_row, seat_number) DO NOTHING
                """,
                [(studio_id, row, number) for row in "ABC" for number in range(1, 6)],
            )
        connection.execute(
            """
            INSERT INTO movies (title, duration_minutes)
            SELECT %s, %s
            WHERE NOT EXISTS (SELECT 1 FROM movies WHERE title = %s)
            """,
            ("Film Demo", 120, "Film Demo"),
        )


def main() -> None:
    seed(Database(Settings.from_env()))
    print("Seed selesai: pelanggan demo, satu cinema/studio, 15 kursi, dan satu film.")


if __name__ == "__main__":
    main()
