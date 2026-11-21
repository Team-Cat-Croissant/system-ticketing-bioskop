"""Alur GUI gagal → retry sukses → laporan pada PostgreSQL dengan rollback fixture."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest

from cinema_ticketing.core.enums import BookingStatus, PaymentStatus, TicketStatus
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.cinemas.service import CinemaService, SeatService, StudioService
from cinema_ticketing.modules.customers.service import CustomerService
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService
from cinema_ticketing.modules.payments.service import PaymentService
from tests.unit.test_gui import drain

pytestmark = pytest.mark.integration


def test_gui_payment_retry_and_four_reports_on_postgres(database, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from cinema_ticketing.gui import app as app_module
    from cinema_ticketing.gui.pages.payments import PaymentDialog
    from cinema_ticketing.gui.pages.reports import REPORTS, WIB

    try:
        probe = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Display Tk tidak tersedia: {exc}")
    probe.destroy()
    token = uuid4().hex[:10]
    customer = CustomerService(database).create(f"gui_{token}", f"gui_{token}@example.com")
    cinema = CinemaService(database).create("GUI Payment Cinema", "Jl. Pengujian")
    studio = StudioService(database).create(cinema.id, "GUI Studio")
    seats = [SeatService(database).create_seat(studio.id, "A", i) for i in (1, 2)]
    movie = MovieService(database).create("GUI Payment Movie", 120)
    showtime = ShowtimeService(database).create(
        movie.id, studio.id, datetime.now(UTC) + timedelta(days=1), Decimal("50000.00")
    )
    bookings = BookingService(database)
    reserved = bookings.create_reservation(customer.id, showtime.id, [seat.id for seat in seats])
    errors = Mock()
    monkeypatch.setattr(app_module.messagebox, "showerror", errors)
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda *args, **kwargs: True)
    app = app_module.CinemaApp(database)
    app.withdraw()
    try:
        drain(app, app.tasks)
        app.navigation.show("payments")
        drain(app, app.tasks)
        page = app.navigation._pages["payments"]
        dialog = PaymentDialog(page, reserved.id)
        drain(app, app.tasks)
        dialog.outcome.set("Gagal")
        dialog.process()
        drain(app, app.tasks)
        assert bookings.get(reserved.id).status == BookingStatus.PENDING
        dialog.outcome.set("Berhasil")
        dialog.process()
        drain(app, app.tasks)
        paid = bookings.get_detail(reserved.id)
        assert paid.booking.status == BookingStatus.PAID
        assert {ticket.status for ticket in paid.tickets} == {TicketStatus.ISSUED}
        history = PaymentService(database).list_by_booking(reserved.id)
        assert [row.status for row in history] == [PaymentStatus.SUCCESS, PaymentStatus.FAILED]
        assert history[0].provider_reference != history[1].provider_reference
        dialog.close()
        page.booking_filter.set(str(reserved.id))
        page.load(reset=True)
        drain(app, app.tasks)
        assert len(page.table.tree.get_children()) == 2
        app.navigation.show("reports")
        drain(app, app.tasks)
        reports = app.navigation._pages["reports"]
        reports.start_date.set(datetime.now(WIB).date().isoformat())
        reports.end_date.set(showtime.starts_at.astimezone(WIB).date().isoformat())
        for key, expected in (
            ("revenue", "100,000.00"),
            ("tickets", movie.title),
            ("occupancy", "100.00%"),
            ("payment_success", "50.00%"),
        ):
            reports.report_type.set(REPORTS[key].title)
            reports.load()
            drain(app, app.tasks)
            rows = [
                reports.table.tree.item(item, "values")
                for item in reports.table.tree.get_children()
            ]
            assert any(expected in values for values in rows)
        errors.assert_not_called()
    finally:
        drain(app, app.tasks)
        app.close()
