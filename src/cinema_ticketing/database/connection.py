from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg import Connection

from cinema_ticketing.core.config import Settings


class Database:
    """Satu koneksi per operasi service, ditutup setelah transaksi selesai."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        """Commit saat sukses; rollback dan close otomatis saat exception."""
        with psycopg.connect(
            self._settings.database_url, autocommit=True, connect_timeout=5
        ) as connection:
            with connection.transaction():
                yield connection

    def check_connection(self) -> None:
        with self.transaction() as connection:
            connection.execute("SELECT 1")
