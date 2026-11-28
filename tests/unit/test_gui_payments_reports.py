"""Kontrak GUI pembayaran/laporan dan filter tanggal inklusif WIB."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest
from psycopg import OperationalError

from cinema_ticketing.core.access import StaffRole
from cinema_ticketing.core.enums import BookingStatus, PaymentStatus
from cinema_ticketing.core.exceptions import ConflictError, ValidationError
from cinema_ticketing.modules.bookings.models import Booking
from cinema_ticketing.modules.payments.models import Payment, PaymentResult
from cinema_ticketing.modules.reports.models import (
    MovieTicketReportRow,
    OccupancyReportRow,
    PaymentSuccessReport,
    RevenueReportRow,
)
from tests.unit.gui_support import drain


def test_calendar_dates_cover_entire_last_day_in_wib():
    pytest.importorskip("tkinter")
    from cinema_ticketing.gui.pages.reports import parse_report_dates

    start, end = parse_report_dates("2026-11-21", "2026-11-21")
    assert start.astimezone(UTC) == datetime(2026, 11, 20, 17, tzinfo=UTC)
    assert end.astimezone(UTC) == datetime(2026, 11, 21, 17, tzinfo=UTC)
    assert end - start == timedelta(days=1)


@pytest.mark.parametrize(
    "start,end",
    [
        ("2026-11-22", "2026-11-21"),
        ("", "2026-11-21"),
        ("2026-02-30", "2026-11-21"),
        ("2026-11-21", "9999-12-31"),
    ],
)
def test_invalid_calendar_dates_are_domain_errors(start, end):
    pytest.importorskip("tkinter")
    from cinema_ticketing.gui.pages.reports import parse_report_dates

    with pytest.raises(ValidationError):
        parse_report_dates(start, end)


@pytest.mark.parametrize("value", ["", "abc", "0", "-1", str(2**63)])
def test_booking_id_is_validated_before_service(value):
    pytest.importorskip("tkinter")
    from cinema_ticketing.gui.pages.payments import parse_booking_id

    with pytest.raises(ValidationError):
        parse_booking_id(value)


@pytest.fixture
def payment_gui(monkeypatch, desktop):
    return _payment_report_gui(monkeypatch, desktop, StaffRole.CASHIER)


@pytest.fixture
def report_gui(monkeypatch, desktop):
    return _payment_report_gui(monkeypatch, desktop, StaffRole.MANAGER)


def _payment_report_gui(monkeypatch, desktop, role):
    from cinema_ticketing.gui import app as app_module
    from cinema_ticketing.gui.pages import bookings as booking_pages
    from cinema_ticketing.gui.pages import payments, reports

    now = datetime.now(UTC)
    booking = Booking(
        booking_id=7,
        customer_id=1,
        booking_code="BOOK-DEMO-7",
        status=BookingStatus.PENDING,
        total_amount=Decimal("100000.00"),
        expires_at=now + timedelta(minutes=10),
        created_at=now,
    )
    failed = Payment(
        payment_id=8,
        booking_id=7,
        provider_reference="PAY-FAILED",
        payment_method="CASH",
        amount=booking.total_amount,
        status=PaymentStatus.FAILED,
        paid_at=None,
        created_at=now,
    )
    service, bookings, report_service = Mock(), Mock(), Mock()
    service.list.return_value = [failed]
    service.list_by_booking.return_value = [failed]
    service.get.return_value = failed
    bookings.payment_preview.return_value = (booking, None)
    bookings.list.return_value = []

    def process(booking_id, amount, method, *, provider_reference, simulate_success):
        payment = replace(
            failed,
            payment_id=9,
            payment_method=method,
            status=PaymentStatus.SUCCESS if simulate_success else PaymentStatus.FAILED,
            provider_reference=provider_reference or "AUTO-REFERENCE",
        )
        return PaymentResult(
            payment=payment,
            booking=replace(booking, status=BookingStatus.PAID) if simulate_success else booking,
            tickets=[],
        )

    service.process_payment.side_effect = process
    report_service.revenue_by_day.return_value = [
        RevenueReportRow(
            day=datetime(2026, 11, 21, tzinfo=UTC), payment_count=1, revenue=Decimal("100000.00")
        )
    ]
    report_service.tickets_per_movie.return_value = [
        MovieTicketReportRow(
            movie_id=1, title="Film A", paid_tickets=2, revenue=Decimal("100000.00")
        )
    ]
    report_service.occupancy_by_showtime.return_value = [
        OccupancyReportRow(
            showtime_id=2,
            movie_title="Film A",
            studio_name="Studio 1",
            cinema_name="Cinema 1",
            starts_at=datetime(2026, 11, 21, 10, tzinfo=UTC),
            total_seats=10,
            sold_tickets=2,
            occupancy_ratio=Decimal("0.2"),
            capacity_source="historical",
        )
    ]
    report_service.payment_success_ratio.return_value = PaymentSuccessReport(
        total_attempts=2,
        success_count=1,
        failed_count=1,
        pending_count=0,
        success_ratio=Decimal("0.5"),
    )
    monkeypatch.setattr(booking_pages, "BookingService", lambda _: bookings)
    monkeypatch.setattr(payments, "PaymentService", lambda _: service)
    monkeypatch.setattr(payments, "BookingService", lambda _: bookings)
    monkeypatch.setattr(reports, "ReportService", lambda _: report_service)
    errors = Mock()
    monkeypatch.setattr(app_module.messagebox, "showerror", errors)
    monkeypatch.setattr(payments.messagebox, "showinfo", Mock())
    monkeypatch.setattr(payments.messagebox, "askyesno", Mock(return_value=True))
    app = desktop(role)
    page_key = "reports" if role == StaffRole.MANAGER else "payments"
    if page_key == "payments":
        app.navigation.show(page_key)
        drain(app, app.tasks)
    return app, app.navigation._pages[page_key], service, bookings, report_service, errors


def test_history_filter_pagination_uses_applied_booking(payment_gui):
    app, page, service, _, _, _ = payment_gui
    payment = service.list.return_value[0]
    service.list_by_booking.return_value = [replace(payment, payment_id=i) for i in range(1, 27)]
    page.booking_filter.set("7")
    page.load(reset=True)
    drain(app, app.tasks)
    service.list_by_booking.assert_called_with(7, limit=26, offset=0)
    page.booking_filter.set("999")  # Belum diterapkan; pagination mengikuti filter sebelumnya.
    page.next.invoke()
    drain(app, app.tasks)
    service.list_by_booking.assert_called_with(7, limit=26, offset=25)
    page.reset_filter()
    drain(app, app.tasks)
    service.list.assert_called_with(limit=26, offset=0)


def test_failed_payment_can_retry_and_success_cannot_be_submitted_twice(payment_gui):
    from cinema_ticketing.gui.pages.payments import PaymentDialog

    app, page, service, _, _, _ = payment_gui
    dialog = PaymentDialog(page, app, 7, on_close=Mock())
    drain(app, app.tasks)
    assert dialog.amount.get() == "100000.00"
    dialog.reference.set("MY-FAILED-REF")
    dialog.outcome.set("Gagal")
    dialog.process()
    drain(app, app.tasks)
    service.process_payment.assert_called_with(
        7, Decimal("100000.00"), "CASH", provider_reference="MY-FAILED-REF", simulate_success=False
    )
    assert dialog.reference.get() == ""
    assert "FAILED" in dialog.result.get()
    assert not dialog.submit_button.instate(["disabled"])
    dialog.outcome.set("Berhasil")
    dialog.process()
    drain(app, app.tasks)
    service.process_payment.assert_called_with(
        7, Decimal("100000.00"), "CASH", provider_reference=None, simulate_success=True
    )
    assert "SUCCESS" in dialog.result.get()
    assert dialog.submit_button.instate(["disabled"])
    dialog.process()
    assert service.process_payment.call_count == 2


def test_booking_edit_invalidates_loaded_amount(payment_gui):
    from cinema_ticketing.gui.pages.payments import PaymentDialog

    app, page, service, _, _, _ = payment_gui
    dialog = PaymentDialog(page, app, on_close=Mock())
    dialog.booking_id.set("7")
    dialog.load_booking()
    drain(app, app.tasks)
    assert dialog.amount.get() == "100000.00"
    dialog.booking_id.set("9")
    assert dialog.booking is None
    assert dialog.amount.get() == ""
    dialog.process()
    service.process_payment.assert_not_called()


def test_payment_error_preserves_form_and_cancel_does_not_write(payment_gui, monkeypatch):
    from cinema_ticketing.gui.pages import payments

    app, page, service, _, _, errors = payment_gui
    dialog = payments.PaymentDialog(page, app, 7, on_close=Mock())
    drain(app, app.tasks)
    monkeypatch.setattr(payments.messagebox, "askyesno", lambda *args, **kwargs: False)
    dialog.process()
    service.process_payment.assert_not_called()
    monkeypatch.setattr(payments.messagebox, "askyesno", lambda *args, **kwargs: True)
    service.process_payment.side_effect = ConflictError("Booking sudah kedaluwarsa.")
    dialog.reference.set("RETRY-REF")
    dialog.process()
    drain(app, app.tasks)
    assert "kedaluwarsa" in errors.call_args.args[1]
    assert dialog.winfo_exists()
    assert dialog.reference.get() == "RETRY-REF"
    assert not dialog.submit_button.instate(["disabled"])


def test_retry_from_history_loads_fresh_booking(payment_gui):
    app, page, _, bookings, _, _ = payment_gui
    page.table.tree.selection_set("8")
    page.retry()
    drain(app, app.tasks)
    bookings.payment_preview.assert_called_once_with(7)


def test_paid_booking_cannot_be_processed_from_form(payment_gui):
    from cinema_ticketing.gui.pages.payments import PaymentDialog

    app, page, service, bookings, _, _ = payment_gui
    booking, _ = bookings.payment_preview.return_value
    bookings.payment_preview.return_value = (
        replace(booking, status=BookingStatus.PAID),
        "Booking tidak dapat dibayar (status PAID).",
    )
    dialog = PaymentDialog(page, app, 7, on_close=Mock())
    drain(app, app.tasks)
    assert dialog.submit_button.instate(["disabled"])
    assert "PAID" in dialog.result.get()
    dialog.submit_button.invoke()
    service.process_payment.assert_not_called()


@pytest.mark.parametrize(
    "key,method,expected",
    [
        ("revenue", "revenue_by_day", "100,000.00"),
        ("tickets", "tickets_per_movie", "100,000.00"),
        ("occupancy", "occupancy_by_showtime", "20.00%"),
        ("payment_success", "payment_success_ratio", "50.00%"),
    ],
)
def test_all_reports_dispatch_service_and_display_actual_results(report_gui, key, method, expected):
    from cinema_ticketing.gui.pages.reports import REPORTS

    app, page, _, _, service, _ = report_gui
    service.reset_mock()
    page.start_date.set("2026-11-21")
    page.end_date.set("2026-11-21")
    page.report_type.set(REPORTS[key].title)
    page.load()
    drain(app, app.tasks)
    start, end = getattr(service, method).call_args.args
    assert start.astimezone(UTC) == datetime(2026, 11, 20, 17, tzinfo=UTC)
    assert end.astimezone(UTC) == datetime(2026, 11, 21, 17, tzinfo=UTC)
    values = page.table.tree.item(page.table.tree.get_children()[0], "values")
    assert expected in values
    assert "2026-11-21 s.d. 2026-11-21 (WIB)" in page.period.get()
    if key == "occupancy":
        assert "21-11-2026 17:00" in values


def test_report_error_preserves_previous_data_and_invalid_range_does_not_query(report_gui):
    app, page, _, _, service, errors = report_gui
    previous_table, previous_period = page.table, page.period.get()
    service.reset_mock()
    page.start_date.set("2026-11-22")
    page.end_date.set("2026-11-21")
    page.load()
    service.revenue_by_day.assert_not_called()
    service.revenue_by_day.side_effect = OperationalError("password=secret")
    page.start_date.set("2026-11-21")
    page.load()
    drain(app, app.tasks)
    assert page.table is previous_table
    assert page.period.get() == previous_period
    assert "secret" not in errors.call_args.args[1]


def test_report_displays_tickets_when_historical_capacity_is_unknown(report_gui):
    from cinema_ticketing.gui.pages.reports import REPORTS

    app, page, _, _, service, _ = report_gui
    historical = service.occupancy_by_showtime.return_value[0]
    service.occupancy_by_showtime.return_value = [
        replace(historical, total_seats=None, occupancy_ratio=None, capacity_source="unknown")
    ]
    page.report_type.set(REPORTS["occupancy"].title)
    page.load()
    drain(app, app.tasks)
    (row,) = page.table.tree.get_children()
    assert page.table.tree.item(row, "values")[-4:] == ("—", "2", "—", "Tidak diketahui")


def test_empty_reports_do_not_keep_stale_rows(report_gui):
    from cinema_ticketing.gui.pages.reports import REPORTS

    app, page, _, _, service, _ = report_gui
    service.revenue_by_day.return_value = []
    page.load()
    drain(app, app.tasks)
    assert not page.table.tree.get_children()
    assert "Tidak ada data" in page.summary.get()
    page.report_type.set(REPORTS["payment_success"].title)
    service.payment_success_ratio.return_value = PaymentSuccessReport(
        total_attempts=0,
        success_count=0,
        failed_count=0,
        pending_count=0,
        success_ratio=Decimal("0"),
    )
    page.load()
    drain(app, app.tasks)
    assert "Belum ada percobaan" in page.summary.get()
