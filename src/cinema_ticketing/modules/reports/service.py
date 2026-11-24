"""Layanan laporan: validasi rentang waktu dan orchestration query agregasi."""

from datetime import datetime

from cinema_ticketing.core.access import Permission
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.reports.models import (
    MovieTicketReportRow,
    OccupancyReportRow,
    PaymentSuccessReport,
    RevenueReportRow,
)
from cinema_ticketing.modules.reports.repository import ReportRepository
from cinema_ticketing.modules.reports.validators import validate_report_range


class ReportService:
    """Membaca laporan tanpa mengubah data transaksi."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def revenue_by_day(self, start: datetime, end: datetime) -> list[RevenueReportRow]:
        valid_start, valid_end = validate_report_range(start, end)
        with self._database.transaction(Permission.REPORT_READ) as connection:
            return ReportRepository(connection).revenue_by_day(valid_start, valid_end)

    def tickets_per_movie(self, start: datetime, end: datetime) -> list[MovieTicketReportRow]:
        valid_start, valid_end = validate_report_range(start, end)
        with self._database.transaction(Permission.REPORT_READ) as connection:
            return ReportRepository(connection).tickets_per_movie(valid_start, valid_end)

    def occupancy_by_showtime(self, start: datetime, end: datetime) -> list[OccupancyReportRow]:
        valid_start, valid_end = validate_report_range(start, end)
        with self._database.transaction(Permission.REPORT_READ) as connection:
            return ReportRepository(connection).occupancy_by_showtime(valid_start, valid_end)

    def payment_success_ratio(self, start: datetime, end: datetime) -> PaymentSuccessReport:
        valid_start, valid_end = validate_report_range(start, end)
        with self._database.transaction(Permission.REPORT_READ) as connection:
            return ReportRepository(connection).payment_success_ratio(valid_start, valid_end)
