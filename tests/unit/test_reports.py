"""Unit test model dan validator laporan."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.modules.reports import service as report_module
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
        capacity_source="historical",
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


@pytest.mark.parametrize(
    "method",
    [
        "revenue_by_day",
        "tickets_per_movie",
        "occupancy_by_showtime",
        "payment_success_ratio",
    ],
)
def test_report_queries_require_manager_permission_and_valid_range(
    monkeypatch, transaction_db, method
):
    database, connection = transaction_db
    service_method = getattr(report_module.ReportService(database), method)
    repository = Mock()
    repo_method = getattr(repository, method)
    factory = Mock(return_value=repository)
    monkeypatch.setattr(report_module, "ReportRepository", factory)

    with pytest.raises(ValidationError):
        service_method(NOW, NOW)
    database.transaction.assert_not_called()
    end = NOW + timedelta(days=1)
    assert service_method(NOW, end) is repo_method.return_value
    database.transaction.assert_called_once_with(Permission.REPORT_READ)
    factory.assert_called_once_with(connection)
    repo_method.assert_called_once_with(NOW, end)
