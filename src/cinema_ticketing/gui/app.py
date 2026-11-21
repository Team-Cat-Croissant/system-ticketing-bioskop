"""Kerangka desktop dan startup terpisah dari CLI."""

import sys
import tkinter as tk
from tkinter import messagebox, ttk

from psycopg import Error as DatabaseError

from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import CinemaError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.gui.navigation import Navigation, PageSpec
from cinema_ticketing.gui.pages.cinemas import CinemasPage
from cinema_ticketing.gui.pages.customers import CustomersPage
from cinema_ticketing.gui.pages.movies import MoviesShowtimesPage
from cinema_ticketing.gui.pages.payments import PaymentsPage
from cinema_ticketing.gui.pages.reports import ReportsPage
from cinema_ticketing.gui.tasks import TaskRunner
from cinema_ticketing.gui.theme import configure_theme


class PlannedPage(ttk.Frame):
    def __init__(self, parent, title: str, owner: str) -> None:
        super().__init__(parent, padding=32)
        ttk.Label(self, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            self,
            text=f"Halaman belum tersedia. Pengembangan GUI bagian ini ditangani {owner}.",
            style="Subtitle.TLabel",
            wraplength=650,
        ).pack(anchor="w", pady=16)


class CinemaApp(tk.Tk):
    def __init__(self, database: Database) -> None:
        super().__init__()
        self.database = database
        self.title("Cinema • Ticketing Management")
        self.geometry("1200x760")
        self.minsize(1000, 680)
        configure_theme(self)
        self._disabled_widgets = []
        self.tasks = TaskRunner(self, self._set_busy, self.show_error)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.content = ttk.Frame(self)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.rowconfigure(0, weight=1)
        self.content.columnconfigure(0, weight=1)
        self.navigation = Navigation(self, self.content, self)
        self.navigation.grid(row=0, column=0, sticky="ns")
        self.status = tk.StringVar(value="Siap")
        footer = ttk.Frame(self, padding=(16, 8))
        footer.grid(row=1, column=0, columnspan=2, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, textvariable=self.status, style="Subtitle.TLabel").grid(row=0, column=0)
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=120)
        self.progress.grid(row=0, column=1, padx=16)
        ttk.Button(footer, text="Cek koneksi", command=self.check_connection).grid(row=0, column=2)
        self.navigation.register(PageSpec("customers", "Customer & Profile", CustomersPage))
        self.navigation.register(PageSpec("cinemas", "Bioskop & Studio", CinemasPage))
        self.navigation.register(PageSpec("movies", "Film & Jadwal", MoviesShowtimesPage))
        self.navigation.register(
            PageSpec(
                "bookings",
                "Booking & Tiket",
                lambda parent, app: PlannedPage(parent, "Booking & Tiket", "Adam"),
            )
        )
        self.navigation.register(PageSpec("payments", "Pembayaran", PaymentsPage))
        self.navigation.register(PageSpec("reports", "Laporan", ReportsPage))
        self.navigation.show("customers")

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
                    elif isinstance(widget, tk.Text) and widget.cget("state") != "disabled":
                        widget.configure(state="disabled")
                        self._disabled_widgets.append(widget)
                    disable(widget)

            disable(self)
        else:
            self.progress.stop()
            for widget in self._disabled_widgets:
                if widget.winfo_exists():
                    if isinstance(widget, tk.Text):
                        widget.configure(state="normal")
                    else:
                        widget.state(["!disabled"])
            self._disabled_widgets.clear()
            self.status.set("Siap")

    def show_error(self, exc: Exception) -> None:
        if isinstance(exc, CinemaError):
            text = str(exc)
        elif isinstance(exc, DatabaseError):
            text = "Operasi PostgreSQL gagal. Periksa koneksi dan jalankan migration database."
        else:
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
        self.tasks.close()
        self.destroy()


def main() -> int:
    try:
        settings = Settings.from_env()
    except CinemaError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    try:
        app = CinemaApp(Database(settings))
    except tk.TclError:
        print("GUI memerlukan desktop/display aktif dengan Tkinter tersedia.", file=sys.stderr)
        return 1
    app.mainloop()
    return 0
