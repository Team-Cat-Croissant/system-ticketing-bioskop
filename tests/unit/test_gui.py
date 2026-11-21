"""Kontrak GUI memakai service pengganti, tanpa koneksi PostgreSQL.

Tes widget dilewati jika Tk/display tidak tersedia; tes worker tetap berjalan.
"""

import threading
import time
from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from psycopg import OperationalError

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.gui.tasks import TaskRunner
from cinema_ticketing.modules.customers.models import Customer, CustomerDetail, Profile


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


def drain(root, tasks):
    deadline = time.monotonic() + 5
    while tasks.busy and time.monotonic() < deadline:
        root.update()
        time.sleep(0.005)
    assert not tasks.busy, "Worker GUI tidak selesai dalam batas waktu tes."
    root.update()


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
def gui(monkeypatch):
    tk = pytest.importorskip("tkinter")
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
    service, profiles = Mock(), Mock()
    service.list.return_value = [customer]
    service.search.return_value = [customer]
    service.get_detail.return_value = CustomerDetail(customer=customer, profile=profile)
    monkeypatch.setattr(pages, "CustomerService", lambda _: service)
    monkeypatch.setattr(pages, "ProfileService", lambda _: profiles)
    errors = Mock()
    monkeypatch.setattr(app_module.messagebox, "showerror", errors)
    monkeypatch.setattr(pages.messagebox, "showinfo", Mock())
    monkeypatch.setattr(pages.messagebox, "askyesno", Mock(return_value=True))
    try:
        probe = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Display Tk tidak tersedia: {exc}")
    probe.destroy()
    app = app_module.CinemaApp(Mock())
    app.withdraw()
    drain(app, app.tasks)
    page = app.navigation._pages["customers"]
    try:
        yield app, page, service, profiles, errors
    finally:
        drain(app, app.tasks)
        app.close()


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


@pytest.mark.parametrize("include_profile", [True, False])
def test_create_dispatches_atomic_profile_operation(gui, include_profile):
    from cinema_ticketing.gui.pages.customers import CustomerEditor

    app, page, service, _, _ = gui
    editor = CustomerEditor(page)
    editor.values["username"].set("new-user")
    editor.values["email"].set("new@example.com")
    editor.include_profile.set(include_profile)
    editor.toggle_profile()
    if include_profile:
        editor.profile_widgets[0].insert("1.0", "Nama Baru")
    editor.save()
    drain(app, app.tasks)
    if include_profile:
        service.create.assert_not_called()
        assert service.create_with_profile.call_args.kwargs["profile"].full_name == "Nama Baru"
    else:
        service.create.assert_called_once_with("new-user", "new@example.com", "")
        service.create_with_profile.assert_not_called()
    assert not editor.winfo_exists()


def test_edit_prefills_all_fields_and_can_preserve_profile(gui):
    from cinema_ticketing.gui.pages.customers import CustomerEditor

    app, page, service, _, _ = gui
    editor = CustomerEditor(page, service.get_detail.return_value)
    assert editor.values["phone"].get() == "+6281234567890"
    assert editor.profile_widgets[2].get("1.0", "end-1c") == "Profil awal"
    editor.include_profile.set(False)
    editor.toggle_profile()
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
    assert not editor.profile_widgets[0].cget("state") == "normal"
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


def test_status_and_delete_require_confirmation(gui, monkeypatch):
    from cinema_ticketing.gui.pages import customers as pages

    app, page, service, _, _ = gui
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


def test_delete_profile_preserves_customer(gui):
    from cinema_ticketing.gui.pages.customers import CustomerDetails

    app, page, service, profiles, _ = gui
    dialog = CustomerDetails(page, service.get_detail.return_value)
    dialog.delete_profile()
    drain(app, app.tasks)
    profiles.delete.assert_called_once_with(1)
    service.delete.assert_not_called()
    assert not dialog.winfo_exists()


def test_navigation_reuses_pages_and_does_not_access_other_domains(gui):
    app, page, service, _, _ = gui
    service.reset_mock()
    for key in ("cinemas", "movies", "bookings", "payments", "reports", "customers"):
        app.navigation.show(key)
    assert app.navigation._pages["customers"] is page
    service.list.assert_not_called()
