import argparse
import sys

from sqlalchemy.exc import SQLAlchemyError

from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import ConfigurationError
from cinema_ticketing.database.session import Database


def main() -> int:
    parser = argparse.ArgumentParser(description="Cinema Ticketing Management System")
    parser.add_argument("--check-db", action="store_true", help="Periksa koneksi tanpa membuka GUI")
    args = parser.parse_args()
    try:
        settings = Settings.from_env()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    database = Database(settings)
    try:
        if args.check_db:
            try:
                database.check_connection()
            except SQLAlchemyError:
                print("Koneksi PostgreSQL gagal. Periksa DATABASE_URL dan server.", file=sys.stderr)
                return 1
            print("Koneksi PostgreSQL berhasil.")
            return 0

        # Headless commands tidak memerlukan instalasi Tkinter.
        try:
            import tkinter as tk

            from cinema_ticketing.ui.main_window import MainWindow
        except ImportError:
            print(
                "Tkinter belum tersedia. Instal paket python3-tk untuk Python Anda.",
                file=sys.stderr,
            )
            return 1
        try:
            window = MainWindow(database, settings.app_name)
        except tk.TclError:
            print("GUI memerlukan sesi desktop/display yang aktif.", file=sys.stderr)
            return 1
        window.mainloop()
        return 0
    finally:
        database.close()


if __name__ == "__main__":
    raise SystemExit(main())
