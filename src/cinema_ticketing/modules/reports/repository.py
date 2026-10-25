from psycopg import Connection


class ReportRepository:
    """Tambahkan SQL JOIN dan agregasi eksplisit untuk laporan di sini."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection
