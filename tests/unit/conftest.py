import gc
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, Mock

import pytest

from cinema_ticketing.modules.staff import StaffSession
from tests.unit.gui_support import drain


@pytest.fixture
def transaction_db():
    database, connection = Mock(), Mock()
    transaction = MagicMock()
    transaction.__enter__.return_value = connection
    database.transaction.return_value = transaction
    return database, connection


@pytest.fixture
def desktop(monkeypatch):
    tk = pytest.importorskip("tkinter")
    from cinema_ticketing.gui import app as app_module

    staff = Mock()
    monkeypatch.setattr(app_module, "StaffService", lambda _: staff)
    for name in ("showerror", "showinfo", "showwarning", "askyesno"):
        monkeypatch.setattr(app_module.messagebox, name, Mock(return_value=True))

    apps = []

    def open_desktop(role=None):
        # Finalize widgets from the previous test on the Tk main thread.
        gc.collect()
        try:
            app = app_module.CinemaApp(Mock())
        except tk.TclError as exc:
            if "display" in str(exc).lower():
                pytest.skip(f"Display Tk tidak tersedia: {exc}")
            raise
        apps.append(app)
        app.withdraw()
        if role is not None:
            app._show_desktop(
                StaffSession("test-session", "staf", role, datetime.now(UTC) + timedelta(hours=1))
            )
            drain(app, app.tasks)
        return app

    yield open_desktop

    for app in reversed(apps):
        drain(app, app.tasks)
        app._close_window()
