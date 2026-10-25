from cinema_ticketing.database.connection import Database


class ReportService:
    """Tambahkan validasi rentang waktu dan orchestration query laporan di sini."""

    def __init__(self, database: Database) -> None:
        self._database = database
