import logging
import sys
from collections.abc import Sequence

from psycopg import Error as DatabaseError

from cinema_ticketing.cli.output import print_json
from cinema_ticketing.cli.parser import build_parser
from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import CinemaError
from cinema_ticketing.database.connection import Database

logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.check_db and args.command is not None:
        parser.error("Jalankan --check-db tanpa subperintah.")
    if not args.check_db and args.command is None:
        parser.print_help()
        return 0

    try:
        database = Database(Settings.from_env())
        if args.check_db:
            database.check_connection()
            print("Koneksi PostgreSQL berhasil.")
        else:
            print_json(args.handler(args, database))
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
