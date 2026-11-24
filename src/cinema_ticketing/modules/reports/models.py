"""Baris hasil agregasi laporan; tidak memiliki tabel domain tersendiri."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, kw_only=True)
class RevenueReportRow:
    """Pendapatan dari payment SUCCESS per hari."""

    day: datetime
    payment_count: int
    revenue: Decimal


@dataclass(frozen=True, kw_only=True)
class MovieTicketReportRow:
    """Jumlah tiket terjual dan pendapatan per film."""

    movie_id: int
    title: str
    paid_tickets: int
    revenue: Decimal


@dataclass(frozen=True, kw_only=True)
class OccupancyReportRow:
    """Tingkat okupansi kursi per jadwal tayang."""

    showtime_id: int
    movie_title: str
    studio_name: str
    cinema_name: str
    starts_at: datetime
    total_seats: int | None
    sold_tickets: int
    occupancy_ratio: Decimal | None
    capacity_source: str


@dataclass(frozen=True, kw_only=True)
class PaymentSuccessReport:
    """Rasio keberhasilan seluruh percobaan pembayaran pada rentang waktu."""

    total_attempts: int
    success_count: int
    failed_count: int
    pending_count: int
    success_ratio: Decimal
