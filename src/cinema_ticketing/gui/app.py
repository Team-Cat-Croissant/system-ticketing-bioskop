"""Kerangka desktop dan startup terpisah dari CLI."""

import logging
import signal
import sys
import tkinter as tk
from datetime import UTC, datetime
from functools import partial
from tkinter import messagebox, ttk

from psycopg import Error as DatabaseError

from cinema_ticketing.core.access import Permission, allows
from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import AuthenticationError, CinemaError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.gui.navigation import Navigation, PageSpec
from cinema_ticketing.gui.pages.bookings import BookingsPage
from cinema_ticketing.gui.pages.cinemas import CinemasPage
from cinema_ticketing.gui.pages.customers import CustomersPage
from cinema_ticketing.gui.pages.movies import MoviesShowtimesPage
from cinema_ticketing.gui.pages.payments import PaymentsPage
from cinema_ticketing.gui.pages.reports import ReportsPage
from cinema_ticketing.gui.tasks import TaskRunner
from cinema_ticketing.gui.theme import configure_theme
from cinema_ticketing.modules.staff import StaffService, StaffSession

logger = logging.getLogger(__name__)


class CinemaApp(tk.Tk):
    def __init__(self, database: Database) -> None:
        super().__init__()
        self._base_database = database
        self.database = database
        self._staff = StaffService(database)
        self._session: StaffSession | None = None
        self._expiry_timer: str | None = None
        self.title("Cinema • Ticketing Management")
        self.geometry("1200x760")
        self.minsize(1000, 680)
        configure_theme(self)
        self._disabled_widgets = []
        self.tasks = TaskRunner(self, self._set_busy, self.show_error)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.workspace = ttk.Frame(self)
        self.workspace.grid(row=0, column=0, sticky="nsew")
        self.status = tk.StringVar(value="Siap")
        footer = ttk.Frame(self, padding=(16, 8))
        footer.grid(row=1, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, textvariable=self.status, style="Subtitle.TLabel").grid(row=0, column=0)
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=120)
        self.progress.grid(row=0, column=1, padx=16)
        ttk.Button(footer, text="Cek koneksi", command=self.check_connection).grid(row=0, column=2)
        self.identity = tk.StringVar()
        ttk.Label(footer, textvariable=self.identity).grid(row=0, column=3, padx=12)
        self.logout_button = ttk.Button(footer, text="Keluar akun", command=self.logout)
        self.logout_button.grid(row=0, column=4)
        self._show_login()

    def can(self, permission: Permission) -> bool:
        return self._session is not None and allows(self._session.role, permission)

    def _clear_workspace(self) -> None:
        for widget in self.workspace.winfo_children():
            widget.destroy()
        self.navigation = None

    def _show_login(self) -> None:
        if self._expiry_timer is not None:
            self.after_cancel(self._expiry_timer)
            self._expiry_timer = None
        self._session = None
        self.database = self._base_database
        self._clear_workspace()
        self.identity.set("")
        self.logout_button.grid_remove()
        form = ttk.Frame(self.workspace, padding=32)
        form.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(form, text="Masuk sebagai staf", style="Title.TLabel").pack(anchor="w")
        ttk.Label(form, text="Username").pack(anchor="w", pady=(20, 4))
        username = ttk.Entry(form, width=34)
        username.pack(fill="x")
        ttk.Label(form, text="Password").pack(anchor="w", pady=(12, 4))
        password = ttk.Entry(form, show="*", width=34)
        password.pack(fill="x")

        def login(_event=None):
            if self.tasks.busy:
                return
            name, secret = username.get(), password.get()
            password.delete(0, tk.END)
            self.tasks.submit(lambda: self._staff.authenticate(name, secret), self._show_desktop)

        ttk.Button(form, text="Masuk", style="Accent.TButton", command=login).pack(
            anchor="e", pady=(16, 0)
        )
        username.bind("<Return>", lambda _: password.focus_set())
        password.bind("<Return>", login)
        username.focus_set()

    def _show_desktop(self, session: StaffSession) -> None:
        self._session = session
        self.database = self._base_database.with_session(session.token)
        self._clear_workspace()
        self.identity.set(f"{session.username} · {session.role.label}")
        self.logout_button.grid()
        shell = ttk.Frame(self.workspace)
        shell.pack(fill="both", expand=True)
        shell.rowconfigure(0, weight=1)
        shell.columnconfigure(1, weight=1)
        content = ttk.Frame(shell)
        content.grid(row=0, column=1, sticky="nsew")
        content.rowconfigure(0, weight=1)
        content.columnconfigure(0, weight=1)
        nav = self.navigation = Navigation(shell, content, self)
        nav.grid(row=0, column=0, sticky="ns")
        pages = (
            PageSpec("cinemas", "Bioskop & Studio", CinemasPage, Permission.CATALOG_WRITE),
            PageSpec("movies", "Film & Jadwal", MoviesShowtimesPage, Permission.CATALOG_WRITE),
            PageSpec("bookings", "Jual Tiket", BookingsPage, Permission.BOOKING_WRITE),
            PageSpec("history", "Riwayat Reservasi", BookingsPage, Permission.BOOKING_EXPIRE),
            PageSpec("customers", "Pelanggan", CustomersPage, Permission.CUSTOMER_READ),
            PageSpec("payments", "Pembayaran", PaymentsPage, Permission.PAYMENT),
            PageSpec("reports", "Laporan", ReportsPage, Permission.REPORT_READ),
        )
        visible = [page for page in pages if self.can(page.permission)]
        for page in visible:
            nav.register(page)
        nav.show(visible[0].key)
        remaining = session.expires_at - datetime.now(UTC)
        self._expiry_timer = self.after(
            max(0, int(remaining.total_seconds() * 1000)), self._expire_session
        )

    def _expire_session(self) -> None:
        self._expiry_timer = None
        if self.tasks.busy:
            self._expiry_timer = self.after(200, self._expire_session)
            return
        self._show_login()
        self.status.set("Sesi berakhir. Masuk kembali.")

    def _revoke(self, session: StaffSession) -> None:
        try:
            self._staff.logout(session)
        except DatabaseError as exc:
            logger.warning("Gagal mencabut sesi staf (SQLSTATE %s)", exc.sqlstate)

    def logout(self) -> None:
        session = self._session
        if session is not None and not self.tasks.busy:
            self.tasks.submit(lambda: self._revoke(session), lambda _: self._show_login())

    def _set_busy(self, busy: bool) -> None:
        if busy:
            self.status.set("Memproses…")
            self.progress.start(12)

            def disable(parent):
                for widget in parent.winfo_children():
                    if isinstance(
                        widget, (ttk.Button, ttk.Entry, ttk.Checkbutton, ttk.Treeview)
                    ) and not widget.instate(["disabled"]):
                        widget.state(["disabled"])
                        self._disabled_widgets.append(widget)
                    elif isinstance(widget, (tk.Button, tk.Text)) and (
                        widget.cget("state") != "disabled"
                    ):
                        widget.configure(state="disabled")
                        self._disabled_widgets.append(widget)
                    disable(widget)

            disable(self)
        else:
            self.progress.stop()
            for widget in self._disabled_widgets:
                if widget.winfo_exists():
                    if isinstance(widget, (tk.Button, tk.Text)):
                        widget.configure(state="normal")
                    else:
                        widget.state(["!disabled"])
            self._disabled_widgets.clear()
            self.status.set("Siap")

    def show_error(self, exc: Exception) -> None:
        if isinstance(exc, AuthenticationError) and self._session is not None:
            self._show_login()
        if isinstance(exc, CinemaError):
            text = str(exc)
        elif isinstance(exc, DatabaseError):
            logger.debug("Operasi GUI gagal (SQLSTATE %s)", exc.sqlstate)
            text = "Operasi PostgreSQL gagal. Periksa koneksi dan jalankan migration database."
        else:
            logger.debug("Operasi GUI gagal (%s)", type(exc).__name__)
            text = "Terjadi kesalahan aplikasi. Tutup dialog dan coba muat ulang data."
        self.status.set("Operasi gagal")
        messagebox.showerror("Operasi gagal", text, parent=self.focus_get() or self)

    def check_connection(self) -> None:
        self.tasks.submit(
            self.database.check_connection,
            lambda _: self.status.set("Koneksi PostgreSQL berhasil."),
        )

    def close(self) -> None:
        if self.tasks.busy:
            messagebox.showinfo(
                "Sedang memproses", "Tunggu operasi selesai sebelum menutup.", parent=self
            )
            return
        session = self._session
        if session is not None:
            self.tasks.submit(lambda: self._revoke(session), lambda _: self._close_window())
        else:
            self._close_window()

    def _close_window(self, *, interrupted: bool = False) -> None:
        session = self._session if interrupted else None
        self.tasks.close(partial(self._revoke, session) if session is not None else None)
        self.destroy()


def main() -> int:
    interrupted = False

    def request_interrupt(_signum, _frame) -> None:
        nonlocal interrupted
        interrupted = True

    previous_handler = signal.signal(signal.SIGINT, request_interrupt)
    try:
        try:
            settings = Settings.from_env()
            app = CinemaApp(Database(settings))
        except CinemaError as exc:
            if interrupted:
                return 130
            print(str(exc), file=sys.stderr)
            return 1
        except tk.TclError:
            if interrupted:
                return 130
            print("GUI memerlukan desktop/display aktif dengan Tkinter tersedia.", file=sys.stderr)
            return 1

        def check_interrupt() -> None:
            if interrupted:
                app._close_window(interrupted=True)
            else:
                app.after(100, check_interrupt)

        app.after(0, check_interrupt)
        app.mainloop()
        return 130 if interrupted else 0
    finally:
        signal.signal(signal.SIGINT, previous_handler)
