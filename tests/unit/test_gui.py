"""Kontrak GUI memakai service pengganti, tanpa koneksi PostgreSQL.

Tes widget dilewati jika Tk/display tidak tersedia; tes worker tetap berjalan.
"""

import threading
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest
from psycopg import OperationalError

from cinema_ticketing.core.access import StaffRole
from cinema_ticketing.core.enums import BookingStatus
from cinema_ticketing.core.exceptions import AuthenticationError, ValidationError
from cinema_ticketing.gui.tasks import TaskRunner
from cinema_ticketing.modules.bookings.models import Booking
from cinema_ticketing.modules.customers.models import Customer, CustomerDetail, Profile
from cinema_ticketing.modules.staff import StaffSession
from tests.unit.gui_support import drain


class Scheduler:
    def __init__(self):
        self.callbacks = []

    def after(self, delay, callback):
        self.callbacks.append(callback)
        return callback

    def after_cancel(self, callback):
        self.callbacks.remove(callback)

    def update(self):
        pending, self.callbacks = self.callbacks, []
        for callback in pending:
            callback()


def test_worker_runs_off_main_thread_and_callback_on_main_thread():
    root = Scheduler()
    threads, busy = [], []
    errors = Mock()
    tasks = TaskRunner(root, busy.append, errors)
    main_thread = threading.get_ident()
    try:
        assert tasks.submit(
            threading.get_ident, lambda worker: threads.extend([worker, threading.get_ident()])
        )
        assert not tasks.submit(lambda: None, lambda _: None)
        drain(root, tasks)
        assert threads[0] != main_thread
        assert threads[1] == main_thread
        assert busy == [True, False]
        errors.assert_not_called()
    finally:
        tasks.close()
    assert not tasks.submit(lambda: None, lambda _: None)


def test_worker_error_restores_controls_and_allows_retry():
    root, busy, errors = Scheduler(), [], []
    tasks = TaskRunner(root, busy.append, errors.append)
    error = ValidationError("Email tidak valid.")

    def fail():
        raise error

    try:
        tasks.submit(fail, Mock())
        drain(root, tasks)
        assert errors == [error]
        assert busy == [True, False]
        result = []
        tasks.submit(lambda: 42, result.append)
        drain(root, tasks)
        assert result == [42]
    finally:
        tasks.close()


@pytest.fixture
def gui(monkeypatch, desktop):
    return _customer_gui(monkeypatch, desktop, StaffRole.CASHIER)


@pytest.fixture
def admin_gui(monkeypatch, desktop):
    return _customer_gui(monkeypatch, desktop, StaffRole.OPERATIONS_ADMIN)


def _customer_gui(monkeypatch, desktop, role):
    from cinema_ticketing.gui import app as app_module
    from cinema_ticketing.gui.pages import customers as pages

    customer = Customer(
        customer_id=1,
        username="yusep",
        email="yusep@example.com",
        phone="+6281234567890",
        created_at=datetime.now(UTC),
    )
    profile = Profile(
        profile_id=2,
        customer_id=1,
        full_name="Yusep",
        description="Mahasiswa",
        about="Profil awal",
        created_at=datetime.now(UTC),
    )
    service, bookings = Mock(), Mock()
    service.list.return_value = [customer]
    service.search.return_value = [customer]
    service.get_detail.return_value = CustomerDetail(customer=customer, profile=profile)
    bookings.list_by_customer.return_value = []
    monkeypatch.setattr(pages, "CustomerService", lambda _: service)
    monkeypatch.setattr(pages, "BookingService", lambda _: bookings)
    empty = Mock()
    empty.list.return_value = []
    empty.list_filtered.return_value = []
    monkeypatch.setattr("cinema_ticketing.gui.pages.bookings.BookingService", lambda _: empty)
    monkeypatch.setattr("cinema_ticketing.gui.pages.cinemas.CinemaService", lambda _: empty)
    errors = Mock()
    monkeypatch.setattr(app_module.messagebox, "showerror", errors)
    app = desktop(role)
    app.navigation.show("customers")
    drain(app, app.tasks)
    page = app.navigation._pages["customers"]
    return app, page, service, bookings, errors


def test_gui_search_pagination_and_reset(gui):
    app, page, service, _, _ = gui
    customer = service.list.return_value[0]
    service.search.return_value = [replace(customer, customer_id=index) for index in range(1, 27)]
    page.query.set("yus")
    page.load(reset=True)
    drain(app, app.tasks)
    service.search.assert_called_with("yus", limit=26, offset=0)
    assert not page.next.instate(["disabled"])
    page.next.invoke()
    drain(app, app.tasks)
    service.search.assert_called_with("yus", limit=26, offset=25)
    assert not page.previous.instate(["disabled"])
    page.reset_search()
    drain(app, app.tasks)
    service.list.assert_called_with(limit=26, offset=0)
    assert page.previous.instate(["disabled"])


def test_create_submits_contact_fields(gui):
    from cinema_ticketing.gui.pages.customers import CustomerEditor

    app, page, service, _, _ = gui
    editor = CustomerEditor(page)
    editor.values["username"].set("new-user")
    editor.values["email"].set("new@example.com")
    editor.save()
    drain(app, app.tasks)
    service.create.assert_called_once_with("new-user", "new@example.com", "")
    assert not editor.winfo_exists()


def test_edit_prefills_all_fields_and_can_preserve_profile(gui):
    from cinema_ticketing.gui.pages.customers import CustomerEditor

    app, page, service, _, _ = gui
    editor = CustomerEditor(page, service.get_detail.return_value)
    assert editor.values["username"].get() == "yusep"
    assert editor.values["email"].get() == "yusep@example.com"
    assert editor.values["phone"].get() == "+6281234567890"
    editor.save()
    drain(app, app.tasks)
    service.update.assert_called_once_with(1, "yusep", "yusep@example.com", "+6281234567890")
    service.update_with_profile.assert_not_called()


def test_validation_failure_keeps_form_values_and_allows_retry(gui):
    from cinema_ticketing.gui.pages.customers import CustomerEditor

    app, page, service, _, errors = gui
    service.create.side_effect = ValidationError("Email tidak valid.")
    editor = CustomerEditor(page)
    editor.values["username"].set("draft")
    editor.save()
    drain(app, app.tasks)
    assert editor.winfo_exists()
    assert editor.values["username"].get() == "draft"
    assert errors.call_args.args[1] == "Email tidak valid."
    service.create.side_effect = None
    editor.save()
    drain(app, app.tasks)
    assert not editor.winfo_exists()


def test_database_error_does_not_show_connection_secrets(gui):
    app, page, service, _, errors = gui
    service.list.side_effect = OperationalError("password=secret database diagnostics")
    page.load()
    drain(app, app.tasks)
    text = errors.call_args.args[1]
    assert "PostgreSQL" in text
    assert "secret" not in text
    assert page.table.tree.get_children() == ("1",)


def test_status_and_delete_require_confirmation(admin_gui, monkeypatch):
    from cinema_ticketing.gui.pages import customers as pages

    app, page, service, _, _ = admin_gui
    page.table.tree.selection_set("1")
    monkeypatch.setattr(pages.messagebox, "askyesno", lambda *args, **kwargs: False)
    page.toggle_active()
    page.delete_customer()
    service.set_active.assert_not_called()
    service.delete.assert_not_called()
    monkeypatch.setattr(pages.messagebox, "askyesno", lambda *args, **kwargs: True)
    page.toggle_active()
    drain(app, app.tasks)
    service.set_active.assert_called_once_with(1, False)
    page.table.tree.selection_set("1")
    page.delete_customer()
    drain(app, app.tasks)
    service.delete.assert_called_once_with(1)


def test_customer_detail_displays_and_paginates_booking_history(gui):
    from cinema_ticketing.gui.pages.customers import CustomerDetails

    app, page, service, bookings, _ = gui
    now = datetime.now(UTC)
    booking = Booking(
        booking_id=7,
        customer_id=1,
        booking_code="BK-20261123-0007",
        status=BookingStatus.PAID,
        total_amount=Decimal("50000.00"),
        expires_at=now,
        created_at=now,
    )
    bookings.list_by_customer.side_effect = [[booking] * 26, []]
    dialog = CustomerDetails(page, service.get_detail.return_value)
    drain(app, app.tasks)
    bookings.list_by_customer.assert_called_with(1, limit=26, offset=0)
    rows = dialog.table.tree.get_children()
    assert len(rows) == 25
    assert booking.booking_code in dialog.table.tree.item(rows[0], "values")
    dialog.next.invoke()
    drain(app, app.tasks)
    bookings.list_by_customer.assert_called_with(1, limit=26, offset=25)
    assert not dialog.table.tree.get_children()
    assert dialog.summary.get() == "Belum ada pesanan."


def test_navigation_reuses_pages_and_does_not_access_other_domains(gui):
    app, page, service, _, _ = gui
    service.reset_mock()
    for key in ("bookings", "customers"):
        app.navigation.show(key)
    assert app.navigation._pages["customers"] is page
    service.list.assert_not_called()


def _login_fields(app):
    from tkinter import ttk

    (form,) = app.workspace.winfo_children()
    children = form.winfo_children()
    username, password = [child for child in children if isinstance(child, ttk.Entry)]
    login_button = next(child for child in children if isinstance(child, ttk.Button))
    return username, password, login_button


@pytest.mark.parametrize(
    ("role", "pages"),
    [
        (StaffRole.CASHIER, {"bookings", "customers", "payments"}),
        (StaffRole.OPERATIONS_ADMIN, {"cinemas", "movies", "history", "customers"}),
        (StaffRole.MANAGER, {"reports"}),
    ],
)
def test_staff_gui_login_exposes_role_pages_then_logout_clears_session(
    desktop, monkeypatch, role, pages
):
    service = Mock()
    service.list.return_value = service.list_filtered.return_value = (
        service.revenue_by_day.return_value
    ) = []
    monkeypatch.setattr("cinema_ticketing.gui.pages.bookings.BookingService", lambda _: service)
    monkeypatch.setattr("cinema_ticketing.gui.pages.cinemas.CinemaService", lambda _: service)
    monkeypatch.setattr("cinema_ticketing.gui.pages.reports.ReportService", lambda _: service)
    app = desktop()
    base_database = app.database
    session = StaffSession("test-token", "staf", role, datetime.now(UTC) + timedelta(hours=1))
    app._staff.authenticate.return_value = session

    username, password, login_button = _login_fields(app)
    username.insert(0, "staf")
    password.insert(0, "test-password")
    login_button.invoke()
    drain(app, app.tasks)

    app._staff.authenticate.assert_called_once_with("staf", "test-password")
    base_database.with_session.assert_called_once_with(session.token)
    assert set(app.navigation._buttons) == pages
    assert role.label in app.identity.get()

    app.logout_button.invoke()
    drain(app, app.tasks)
    app._staff.logout.assert_called_once_with(session)
    assert app.database is base_database
    assert app.navigation is None


def test_staff_gui_login_failure_clears_password_and_keeps_form(desktop):
    from cinema_ticketing.gui.app import messagebox

    app = desktop()
    app._staff.authenticate.side_effect = AuthenticationError("Login ditolak.")
    username, password, login_button = _login_fields(app)
    username.insert(0, "staf")
    password.insert(0, "test-password")
    login_button.invoke()
    drain(app, app.tasks)

    assert messagebox.showerror.call_args.args[1] == "Login ditolak."
    assert username.get() == "staf"
    assert password.get() == ""
    assert app.navigation is None
