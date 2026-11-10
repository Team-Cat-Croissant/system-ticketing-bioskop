"""Unit test model dan validator laporan."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.modules.reports.models import (
    MovieTicketReportRow,
    OccupancyReportRow,
    PaymentSuccessReport,
    RevenueReportRow,
)
from cinema_ticketing.modules.reports.validators import validate_report_range

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def test_report_models_hold_aggregate_values() -> None:
    revenue = RevenueReportRow(day=NOW, payment_count=2, revenue=Decimal("150000.00"))
    movie = MovieTicketReportRow(
        movie_id=1, title="Film", paid_tickets=3, revenue=Decimal("150000.00")
    )
    occupancy = OccupancyReportRow(
        showtime_id=1,
        movie_title="Film",
        studio_name="Studio 1",
        cinema_name="Bioskop",
        starts_at=NOW,
        total_seats=10,
        sold_tickets=4,
        occupancy_ratio=Decimal("0.4000"),
    )
    ratio = PaymentSuccessReport(
        total_attempts=3,
        success_count=2,
        failed_count=1,
        pending_count=0,
        success_ratio=Decimal("0.6667"),
    )
    assert revenue.revenue == Decimal("150000.00")
    assert movie.paid_tickets == 3
    assert occupancy.occupancy_ratio == Decimal("0.4000")
    assert ratio.success_ratio == Decimal("0.6667")


def test_validate_report_range_valid() -> None:
    start, end = validate_report_range(NOW, NOW + timedelta(days=1))
    assert start == NOW
    assert end == NOW + timedelta(days=1)


@pytest.mark.parametrize("start,end", [(NOW, NOW), (NOW, NOW - timedelta(seconds=1))])
def test_validate_report_range_rejects_empty_or_reversed(start, end) -> None:
    with pytest.raises(ValidationError, match="lebih awal"):
        validate_report_range(start, end)


def test_validate_report_range_requires_timezone() -> None:
    with pytest.raises(ValidationError, match="timezone"):
        validate_report_range(datetime(2026, 1, 1), NOW)
    with pytest.raises(ValidationError, match="timezone"):
        validate_report_range(NOW, datetime(2026, 1, 2))


@pytest.mark.parametrize("start,end", [("2026-01-01", NOW), (NOW, "2026-01-02")])
def test_validate_report_range_requires_datetime(start, end) -> None:
    with pytest.raises(ValidationError, match="datetime"):
        validate_report_range(start, end)
