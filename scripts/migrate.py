"""Jalankan migration SQL dari root repository: python -m scripts.migrate."""

import argparse
import sys
from pathlib import Path

from psycopg import Error

from cinema_ticketing.core.config import DATABASE_SCHEMA, Settings
from cinema_ticketing.core.exceptions import ConfigurationError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.database.migrations import apply_migrations


def main() -> int:
    parser = argparse.ArgumentParser(description="Terapkan migration SQL PostgreSQL.")
    parser.add_argument(
        "--adopt-alembic", action="store_true", help="Adopsi skema boilerplate Alembic 0001/0002"
    )
    args = parser.parse_args()
    try:
        database = Database(Settings.from_env())
        directory = Path(__file__).resolve().parents[1] / "migrations"
        applied = apply_migrations(database, directory, adopt_alembic=args.adopt_alembic)
    except (ConfigurationError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Error:
        print(
            "Migrasi gagal dan transaksi dibatalkan. Periksa koneksi serta isi file SQL.",
            file=sys.stderr,
        )
        raise  # Sertakan detail statement/constraint untuk debugging pengembang.
    print(f"Schema: {DATABASE_SCHEMA}")
    print("Migration diterapkan: " + ", ".join(applied) if applied else "Skema sudah terbaru.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
