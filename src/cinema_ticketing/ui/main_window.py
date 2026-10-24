import tkinter as tk
from tkinter import ttk

from cinema_ticketing.database.session import Database
from cinema_ticketing.modules.bookings.views import BookingView
from cinema_ticketing.modules.cinemas.views import CinemaView
from cinema_ticketing.modules.customers.service import CustomerService
from cinema_ticketing.modules.customers.views import CustomerView
from cinema_ticketing.modules.movies.views import MovieView
from cinema_ticketing.modules.payments.views import PaymentView
from cinema_ticketing.modules.reports.views import ReportView
from cinema_ticketing.shared.views import ModuleView


class MainWindow(tk.Tk):
    def __init__(self, database: Database, app_name: str) -> None:
        super().__init__()
        self.title(app_name)
        self.geometry("1100x720")
        self.minsize(900, 600)
        self._database = database
        self.protocol("WM_DELETE_WINDOW", self._close)
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=12, pady=12)
        pages = [
            (
                "Dashboard",
                ModuleView(
                    notebook,
                    title=app_name,
                    description="Boilerplate proyek SBD & PBO. Mulai dari Customer untuk mencoba "
                    "contoh tambah dan daftar pelanggan setelah migrasi database.",
                ),
            ),
            ("Customer", CustomerView(notebook, CustomerService(database))),
            ("Cinema & Studio", CinemaView(notebook)),
            ("Movie & Showtime", MovieView(notebook)),
            ("Booking", BookingView(notebook)),
            ("Payment", PaymentView(notebook)),
            (
                "Riwayat Tiket",
                ModuleView(
                    notebook,
                    title="Riwayat Tiket",
                    description="Daftar tiket pelanggan dan status reservasi atau pembayaran.",
                ),
            ),
            ("Laporan", ReportView(notebook)),
        ]
        for label, page in pages:
            notebook.add(page, text=label)

    def _close(self) -> None:
        self._database.close()
        self.destroy()
