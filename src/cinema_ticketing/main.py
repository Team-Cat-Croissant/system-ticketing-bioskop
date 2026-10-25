import argparse
import sys

from psycopg import Error as DatabaseError

from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import ConfigurationError
from cinema_ticketing.database.connection import Database


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Cinema Ticketing Management System — boilerplate service dan SQL.",
        epilog="Migrasi: python -m scripts.migrate | Seed: python -m scripts.seed",
    )
    parser.add_argument("--check-db", action="store_true", help="Periksa koneksi PostgreSQL")
    args = parser.parse_args()
    if not args.check_db:
        parser.print_help()
        return 0

    try:
        settings = Settings.from_env()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    database = Database(settings)
    try:
        database.check_connection()
    except DatabaseError:
        print("Koneksi PostgreSQL gagal. Periksa DATABASE_URL dan server.", file=sys.stderr)
        return 1
    print("Koneksi PostgreSQL berhasil.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
