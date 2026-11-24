import logging
import os
import sys
import warnings
from collections.abc import Sequence
from getpass import GetPassWarning, getpass

from psycopg import Error as DatabaseError

from cinema_ticketing.cli.output import print_json
from cinema_ticketing.cli.parser import build_parser
from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import CinemaError, ConfigurationError, ValidationError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.staff import StaffService

logger = logging.getLogger(__name__)


def _read_password(prompt: str) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        try:
            return getpass(prompt)
        except GetPassWarning as exc:
            raise ConfigurationError(
                "Gunakan terminal interaktif untuk memasukkan password."
            ) from exc


def _manage_staff(args) -> None:
    url = os.getenv("STAFF_ADMIN_DATABASE_URL", "").strip()
    if not url:
        raise ConfigurationError("Atur STAFF_ADMIN_DATABASE_URL di terminal sebagai operator.")
    staff = StaffService(Database(Settings(url)))
    if args.action == "create":
        password = _read_password("Password akun baru: ")
        if password != _read_password("Ulangi password: "):
            raise ValidationError("Konfirmasi password tidak cocok.")
        staff.provision(args.username, password, args.role)
        print_json({"username": args.username.strip().lower(), "role": args.role})
    else:
        staff.deactivate(args.username)
        print_json({"username": args.username.strip().lower(), "active": False})


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.check_db and args.command is not None:
        parser.error("Jalankan --check-db tanpa subperintah.")
    if not args.check_db and args.command is None:
        parser.print_help()
        return 0

    try:
        if args.command == "staff":
            _manage_staff(args)
            return 0
        database = Database(Settings.from_env())
        if args.check_db:
            database.check_connection()
            print("Koneksi PostgreSQL berhasil.")
        else:
            username = args.staff
            if username is None:
                print("Username staf: ", end="", file=sys.stderr, flush=True)
                username = sys.stdin.readline().strip()
                if not username:
                    raise ConfigurationError("Username staf wajib diisi.")
            staff = StaffService(database)
            session = staff.authenticate(username, _read_password("Password staf: "))
            try:
                result = args.handler(args, database.with_session(session.token))
            finally:
                try:
                    staff.logout(session)
                except DatabaseError as exc:
                    logger.debug("Gagal mengakhiri sesi CLI (SQLSTATE %s)", exc.sqlstate)
            print_json(result)
    except KeyboardInterrupt:
        return 130
    except EOFError:
        print("Input autentikasi tidak lengkap.", file=sys.stderr)
        return 1
    except CinemaError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except DatabaseError as exc:
        logger.debug("Operasi CLI %s gagal (SQLSTATE %s)", args.command, exc.sqlstate)
        print(
            "Operasi PostgreSQL gagal. Periksa DATABASE_URL, server, dan migration skema.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
