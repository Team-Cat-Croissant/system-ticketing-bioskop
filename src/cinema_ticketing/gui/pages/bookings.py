"""Desktop GUI Tkinter + ttk untuk modul Booking & Ticket."""

import tkinter as tk
from collections.abc import Callable
from datetime import UTC, datetime
from tkinter import messagebox, ttk

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.enums import BookingStatus, ShowtimeStatus
from cinema_ticketing.core.exceptions import NotFoundError, ValidationError
from cinema_ticketing.gui import customer_label, format_wib
from cinema_ticketing.gui.catalog import list_catalog
from cinema_ticketing.gui.components.seat_map import SeatMap
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.gui.pages.payments import PaymentDialog
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.bookings.validators import (
    MAX_SEATS_PER_BOOKING,
)
from cinema_ticketing.modules.cinemas.models import Cinema, Studio
from cinema_ticketing.modules.cinemas.service import CinemaService, StudioService
from cinema_ticketing.modules.customers.service import CustomerService
from cinema_ticketing.modules.customers.validators import validate_id
from cinema_ticketing.modules.movies.models import Movie, Showtime, ShowtimeSeatAvailability
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService

PAGE_SIZE = 25
SEARCH_MODES = ["Semua", "ID", "Kode Booking", "ID Pelanggan", "Status"]
STATUS_OPTIONS = ["PENDING", "PAID", "CANCELLED", "EXPIRED"]


def is_booking_expired(expires_at: datetime, reference_time: datetime | None = None) -> bool:
    """Memeriksa apakah waktu kedaluwarsa telah terlampaui dengan normalisasi timezone-aware."""
    now = reference_time or datetime.now(UTC)
    dt_expires = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=UTC)
    dt_now = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    return dt_expires <= dt_now


class BookingDetailDialog(tk.Toplevel):
    """Dialog rincian booking dan tiket."""

    def __init__(self, parent, detail: BookingWithTickets) -> None:
        super().__init__(parent)
        self.title(f"Detail Booking • {detail.booking.booking_code}")
        self.geometry("780x520")
        self.minsize(680, 420)
        self.transient(parent)
        self.grab_set()

        booking = detail.booking
        container = ttk.Frame(self, padding=20)
        container.pack(fill="both", expand=True)

        ttk.Label(container, text="Rincian Pemesanan", style="Title.TLabel").pack(anchor="w")

        info_frame = ttk.LabelFrame(container, text="Informasi Transaksi", padding=12)
        info_frame.pack(fill="x", pady=(12, 16))

        for idx, (label, val) in enumerate(
            (
                ("ID Booking", str(booking.booking_id)),
                ("Kode Booking", booking.booking_code),
                ("Pelanggan", customer_label(booking.customer_id)),
                ("Status Booking", booking.status.value),
                ("Total Biaya", f"Rp {booking.total_amount:,.2f}"),
                ("Batas Waktu", format_wib(booking.expires_at)),
                ("Waktu Dibuat", format_wib(booking.created_at)),
            )
        ):
            row, col = divmod(idx, 2)
            lbl = ttk.Label(info_frame, text=f"{label}:", style="Subtitle.TLabel")
            lbl.grid(row=row, column=col * 2, sticky="w", padx=(8, 4), pady=4)
            val_lbl = ttk.Label(info_frame, text=val, font=("DejaVu Sans", 10, "bold"))
            val_lbl.grid(row=row, column=col * 2 + 1, sticky="w", padx=(0, 24), pady=4)

        ttk.Label(container, text="Daftar Tiket", style="Subtitle.TLabel").pack(
            anchor="w", pady=(0, 4)
        )
        self.table = DataTable(
            container,
            [
                ("id", "ID Tiket", 80),
                ("seat", "ID Kursi", 90),
                ("price", "Harga Snapshot (Rp)", 160),
                ("status", "Status Tiket", 120),
                ("issued", "Waktu Terbit", 190),
            ],
        )
        self.table.pack(fill="both", expand=True)

        for ticket in detail.tickets:
            self.table.tree.insert(
                "",
                "end",
                iid=str(ticket.ticket_id),
                values=(
                    ticket.ticket_id,
                    ticket.seat_id,
                    f"Rp {ticket.ticket_price:,.2f}",
                    ticket.status.value,
                    format_wib(ticket.issued_at),
                ),
            )

        btn_box = ttk.Frame(container)
        btn_box.pack(fill="x", pady=(16, 0))
        ttk.Button(btn_box, text="Tutup", command=self.destroy).pack(side="right")


class CreateReservationDialog(tk.Toplevel):
    """Dialog pembuatan reservasi."""

    def __init__(
        self,
        parent,
        app,
        on_created: Callable[[BookingWithTickets, bool], None],
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.on_created = on_created
        self.booking_service = BookingService(app.database)
        self.customer_service = CustomerService(app.database)
        self.movie_service = MovieService(app.database)
        self.studio_service = StudioService(app.database)
        self.cinema_service = CinemaService(app.database)
        self.showtime_service = ShowtimeService(app.database)

        self._movie_options: dict[str, Movie] = {}
        self._studios_map: dict[int, Studio] = {}
        self._cinemas: dict[int, Cinema] = {}
        self._showtime_options: dict[str, Showtime] = {}
        self._current_showtime: Showtime | None = None

        self.title("Jual Tiket")
        self.geometry("920x730")
        self.minsize(780, 630)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        container = ttk.Frame(self, padding=20)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)
        ttk.Label(container, text="Jual Tiket", style="Title.TLabel").grid(row=0, sticky="w")

        form_frame = ttk.LabelFrame(container, text="Film dan Jadwal", padding=12)
        form_frame.grid(row=1, sticky="ew", pady=10)
        form_frame.columnconfigure(1, weight=1)
        ttk.Label(form_frame, text="Film").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.movie_var = tk.StringVar()
        self.combo_movie = ttk.Combobox(
            form_frame,
            textvariable=self.movie_var,
            state="disabled",
            width=36,
        )
        self.combo_movie.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=4)
        self.combo_movie.bind("<<ComboboxSelected>>", self._on_movie_selected)

        self.movie_status_var = tk.StringVar(value="Memuat film…")
        lbl_movie_status = ttk.Label(
            form_frame, textvariable=self.movie_status_var, style="Subtitle.TLabel"
        )
        lbl_movie_status.grid(row=0, column=2, sticky="w", pady=4)

        ttk.Label(form_frame, text="Jadwal").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.showtime_var = tk.StringVar()
        self.combo_showtime = ttk.Combobox(
            form_frame,
            textvariable=self.showtime_var,
            state="disabled",
            width=48,
        )
        self.combo_showtime.grid(row=1, column=1, sticky="ew", padx=(0, 12), pady=4)
        self.combo_showtime.bind("<<ComboboxSelected>>", self._on_showtime_selected)

        self.showtime_status_var = tk.StringVar(value="Pilih film terlebih dahulu")
        lbl_show_status = ttk.Label(
            form_frame, textvariable=self.showtime_status_var, style="Subtitle.TLabel"
        )
        lbl_show_status.grid(row=1, column=2, sticky="w", pady=4)

        self.selection_summary_var = tk.StringVar(value="Pilih jadwal dan kursi.")

        seat_frame = ttk.LabelFrame(container, text="Denah Kursi Studio", padding=8)
        seat_frame.grid(row=2, sticky="nsew", pady=(0, 10))

        self.seat_map = SeatMap(
            seat_frame,
            selectable=True,
            max_selected=MAX_SEATS_PER_BOOKING,
            on_limit_reached=self._show_seat_limit,
        )
        self.seat_map.pack(fill="both", expand=True)

        summary = ttk.LabelFrame(container, text="Ringkasan Pesanan", padding=12)
        summary.grid(row=3, sticky="ew", pady=(0, 10))
        ttk.Label(summary, textvariable=self.selection_summary_var, wraplength=720).pack(anchor="w")
        customer_row = ttk.Frame(summary)
        customer_row.pack(fill="x", pady=(8, 0))
        self.registered = tk.BooleanVar(value=False)
        self.email_var = tk.StringVar()
        ttk.Checkbutton(
            customer_row,
            text="Pelanggan terdaftar",
            variable=self.registered,
            command=self._toggle_customer,
        ).pack(side="left")
        self.customer_hint = tk.StringVar(value="Pelanggan umum")
        ttk.Label(customer_row, textvariable=self.customer_hint).pack(side="left", padx=8)
        self.email_entry = ttk.Entry(customer_row, textvariable=self.email_var, width=32)

        actions = ttk.Frame(container)
        actions.grid(row=4, sticky="ew")
        ttk.Button(actions, text="Batal", command=self._close).pack(side="left")
        self.pay_button = ttk.Button(
            actions,
            text="Bayar sekarang",
            style="Accent.TButton",
            command=lambda: self._process_reservation(pay_now=True),
        )
        self.pay_button.pack(side="right")
        self.save_button = ttk.Button(
            actions, text="Simpan reservasi", command=self._process_reservation
        )
        self.save_button.pack(side="right", padx=8)
        self.reload_button = ttk.Button(actions, text="Muat ulang", command=self._reload)
        self.reload_button.pack(side="right")
        self.seat_map.on_selection_change = lambda _: self._update_summary()
        self._update_summary()

        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _: self._close())
        self._load_initial_data()

    def _close(self) -> None:
        if not self.app.tasks.busy:
            self.destroy()

    def _toggle_customer(self) -> None:
        if self.registered.get():
            self.customer_hint.set("Email")
            self.email_entry.pack(side="left")
            self.email_entry.focus_set()
        else:
            self.customer_hint.set("Pelanggan umum")
            self.email_var.set("")
            self.email_entry.pack_forget()

    def _reload(self) -> None:
        if self.showtime_var.get():
            self._on_showtime_selected()
        elif self.movie_var.get():
            self._on_movie_selected()
        else:
            self._load_initial_data()

    def _load_initial_data(self) -> None:
        if self.app.tasks.busy:
            return
        self.movie_status_var.set("Memuat film…")

        def work() -> tuple[list[Movie], list[Studio], list[Cinema]]:
            return (
                list_catalog(self.movie_service.list_active),
                list_catalog(self.studio_service.list),
                list_catalog(self.cinema_service.list_active),
            )

        def show(result: tuple[list[Movie], list[Studio], list[Cinema]]) -> None:
            movies, studios, cinemas = result
            self._studios_map = {studio.id: studio for studio in studios}
            self._cinemas = {cinema.id: cinema for cinema in cinemas}
            self._movie_options = {f"{movie.title} (#{movie.id})": movie for movie in movies}
            self.combo_movie.configure(
                state="readonly" if movies else "disabled", values=sorted(self._movie_options)
            )
            self.movie_status_var.set("Pilih film" if movies else "Tidak ada film aktif")

        self.app.tasks.submit(
            work, show, on_failure=lambda _: self.movie_status_var.set("Gagal memuat film")
        )

    def _venue_label(self, showtime: Showtime) -> str:
        studio = self._studios_map.get(showtime.studio_id)
        if studio is None:
            return f"Studio #{showtime.studio_id}"
        cinema = self._cinemas.get(studio.cinema_id)
        cinema_name = cinema.name if cinema else f"Bioskop #{studio.cinema_id}"
        return f"{cinema_name} • {studio.studio_name}"

    def _on_movie_selected(self, event=None) -> None:
        """Handler saat film dipilih; mereset dan memuat jadwal penayangan yang valid."""
        if self.app.tasks.busy:
            return
        title = self.movie_var.get()
        movie = self._movie_options.get(title)
        if not movie:
            self.combo_showtime.configure(state="disabled", values=[])
            self.showtime_var.set("")
            self._current_showtime = None
            self.showtime_status_var.set("Pilih film terlebih dahulu")
            self.seat_map.clear("Pilih film dan jadwal untuk melihat denah kursi.")
            self._update_summary()
            return

        self.showtime_var.set("")
        self._current_showtime = None
        self._showtime_options.clear()
        self.combo_showtime.configure(state="disabled", values=[])
        self.showtime_status_var.set("Memuat jadwal penayangan...")
        self.seat_map.clear("Pilih jadwal penayangan untuk melihat denah kursi.")
        self._update_summary()

        def work() -> list[Showtime]:
            return list_catalog(
                lambda **page: self.showtime_service.list_upcoming(movie_id=movie.id, **page)
            )

        def on_success(showtimes: list[Showtime]) -> None:
            if self.movie_var.get() != title:
                return
            if not showtimes:
                self.combo_showtime.configure(state="disabled", values=[])
                self.showtime_status_var.set("Tidak ada jadwal mendatang untuk film ini")
                return

            options: dict[str, Showtime] = {}
            for st in showtimes:
                label = f"{self._venue_label(st)} • {format_wib(st.starts_at)} (#{st.id})"
                options[label] = st

            self._showtime_options = options
            labels = list(options.keys())
            self.combo_showtime.configure(state="readonly", values=labels)
            self.showtime_status_var.set(f"Tersedia {len(labels)} jadwal penayangan")

        self.app.tasks.submit(
            work,
            on_success,
            on_failure=lambda _: self.showtime_status_var.set("Gagal memuat jadwal"),
        )

    def _on_showtime_selected(self, event=None) -> None:
        """Handler saat jadwal penayangan dipilih; memuat denah kursi studio."""
        if self.app.tasks.busy:
            return
        label = self.showtime_var.get()
        showtime = self._showtime_options.get(label)
        if not showtime:
            return

        self._current_showtime = None
        self.seat_map.clear("Memuat ketersediaan kursi...")
        self._update_summary()
        self.showtime_status_var.set("Memuat kursi…")

        def work() -> ShowtimeSeatAvailability:
            return self.showtime_service.get_seat_availability(showtime.showtime_id)

        def on_success(availability: ShowtimeSeatAvailability) -> None:
            if self.showtime_var.get() != label:
                return
            current = availability.showtime
            if current.status != ShowtimeStatus.SCHEDULED or is_booking_expired(current.starts_at):
                self.seat_map.clear("Jadwal ini sudah tidak tersedia.")
                self.showtime_status_var.set("Jadwal tidak tersedia")
                return
            if current.base_price <= 0:
                self.seat_map.clear("Reservasi Rp0 tidak didukung. Pilih jadwal berbayar.")
                self.showtime_status_var.set("Jadwal Rp0")
                return
            self._current_showtime = current
            self.seat_map.set_availability(availability)
            self._update_summary()
            self.showtime_status_var.set(f"{availability.available_seats} kursi tersedia")

        def on_failure(_: Exception) -> None:
            self.seat_map.clear("Kursi gagal dimuat. Gunakan Muat ulang.")
            self.showtime_status_var.set("Gagal memuat kursi")

        self.app.tasks.submit(work, on_success, on_failure=on_failure)

    def _show_seat_limit(self) -> None:
        messagebox.showwarning(
            "Batas kursi",
            f"Maksimal {MAX_SEATS_PER_BOOKING} kursi per reservasi.",
            parent=self,
        )

    def _update_summary(self) -> None:
        showtime = self._current_showtime
        seats = self.seat_map.selected_labels()
        state = "!disabled" if showtime is not None and seats else "disabled"
        self.pay_button.state([state])
        self.save_button.state([state])
        if showtime is None:
            self.selection_summary_var.set("Pilih jadwal dan kursi.")
            return
        total = showtime.base_price * len(seats)
        movie = self._movie_options[self.movie_var.get()]
        self.selection_summary_var.set(
            f"{movie.title} • {self._venue_label(showtime)} • {format_wib(showtime.starts_at)}\n"
            f"Kursi {', '.join(seats) or '—'} • Total Rp {total:,.2f}"
        )

    def _process_reservation(self, *, pay_now: bool = False) -> None:
        if self.app.tasks.busy:
            return
        showtime = self._current_showtime
        seats = self.seat_map.selected_seat_ids()
        if showtime is None or not seats:
            messagebox.showinfo("Pilih kursi", "Pilih jadwal dan minimal satu kursi.", parent=self)
            return
        email = self.email_var.get().strip() if self.registered.get() else None
        if email == "":
            messagebox.showinfo(
                "Email pelanggan", "Masukkan email pelanggan terdaftar.", parent=self
            )
            return

        def work() -> BookingWithTickets:
            customer_id = None
            if email is not None:
                customer = self.customer_service.find_by_email(email)
                if customer is None:
                    raise NotFoundError("Pelanggan tidak ditemukan. Periksa alamat email.")
                customer_id = customer.id
            return self.booking_service.create_reservation(
                customer_id=customer_id,
                showtime_id=showtime.id,
                seat_ids=seats,
                expected_total=showtime.base_price * len(seats),
            )

        def show(result: BookingWithTickets) -> None:
            self.destroy()
            self.on_created(result, pay_now)

        self.app.tasks.submit(work, show)


class BookingsPage(ttk.Frame):
    """Halaman riwayat pemesanan."""

    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=28)
        self.app = app
        self.service = BookingService(app.database)

        self.offset = 0
        self._filter_mode = "Semua"
        self._filter_query = ""
        self._rows: dict[int, Booking] = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        can_sell = self.app.can(Permission.BOOKING_WRITE)
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew")
        title = "Jual Tiket" if can_sell else "Riwayat Reservasi"
        ttk.Label(header, text=title, style="Title.TLabel").pack(side="left")
        if can_sell:
            ttk.Button(
                header,
                text="+ Penjualan baru",
                style="Accent.TButton",
                command=self.new_reservation,
            ).pack(side="right")
        ttk.Label(
            self,
            text="Cari reservasi, lanjutkan pembayaran, atau lihat tiket.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(6, 20))

        toolbar = ttk.Frame(self)
        toolbar.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        toolbar.columnconfigure(2, weight=1)

        self.filter_type = tk.StringVar(value="Semua")
        cb_filter = ttk.Combobox(
            toolbar,
            textvariable=self.filter_type,
            values=SEARCH_MODES,
            state="readonly",
            width=14,
        )
        cb_filter.grid(row=0, column=0, padx=(0, 8))
        cb_filter.bind("<<ComboboxSelected>>", lambda _: self._on_filter_type_changed())

        self.query_var = tk.StringVar()
        self.entry_query = ttk.Entry(toolbar, textvariable=self.query_var)
        self.entry_query.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(0, 8))
        self.entry_query.bind("<Return>", lambda _: self.load(reset=True))

        self.status_var = tk.StringVar(value="PENDING")
        self.combo_status = ttk.Combobox(
            toolbar,
            textvariable=self.status_var,
            values=STATUS_OPTIONS,
            state="readonly",
            width=14,
        )
        self.combo_status.bind("<<ComboboxSelected>>", lambda _: self.load(reset=True))

        ttk.Button(toolbar, text="Cari", command=lambda: self.load(reset=True)).grid(
            row=0, column=3, padx=(0, 8)
        )
        ttk.Button(toolbar, text="Reset", command=self.reset_search).grid(
            row=0, column=4, padx=(0, 8)
        )
        ttk.Button(toolbar, text="Muat ulang", command=self.load).grid(row=0, column=5)

        if self.app.can(Permission.BOOKING_EXPIRE):
            ttk.Button(
                toolbar,
                text="Bersihkan Kedaluwarsa",
                command=self.expire_stale_batch,
            ).grid(row=0, column=6, padx=(16, 8))
        self.table = DataTable(
            self,
            [
                ("id", "ID", 60),
                ("code", "Kode Booking", 180),
                ("customer", "Pelanggan", 145),
                ("amount", "Total Biaya", 140),
                ("status", "Status", 110),
                ("expires", "Batas Waktu (WIB)", 190),
            ],
        )
        self.table.grid(row=3, column=0, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _: self.show_detail())
        self.table.tree.bind("<Return>", lambda _: self.show_detail())
        self.table.tree.bind("<<TreeviewSelect>>", lambda _: self._update_action_button_states())

        actions = ttk.Frame(self)
        actions.grid(row=4, column=0, sticky="ew", pady=12)

        ttk.Button(actions, text="Detail & Tiket", command=self.show_detail).pack(
            side="left", padx=(0, 8)
        )
        self.btn_pay = ttk.Button(actions, text="Bayar reservasi", command=self.pay_selected)
        if self.app.can(Permission.PAYMENT):
            self.btn_pay.pack(side="left", padx=(0, 8))
        self.btn_pay.state(["disabled"])
        self.btn_cancel = ttk.Button(
            actions, text="Batalkan Reservasi", command=self.cancel_selected
        )
        if self.app.can(Permission.BOOKING_WRITE):
            self.btn_cancel.pack(side="left", padx=(0, 8))
        self.btn_cancel.state(["disabled"])

        self.btn_expire = ttk.Button(actions, text="Kedaluwarsakan", command=self.expire_selected)
        if self.app.can(Permission.BOOKING_EXPIRE):
            self.btn_expire.pack(side="left")
        self.btn_expire.state(["disabled"])

        pager = ttk.Frame(self)
        pager.grid(row=5, column=0, sticky="ew")
        pager.columnconfigure(0, weight=1)

        self.summary = tk.StringVar(value="Belum memuat pemesanan")
        ttk.Label(pager, textvariable=self.summary, style="Subtitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        self.previous = ttk.Button(
            pager, text="Sebelumnya", command=lambda: self.load(offset=self.offset - PAGE_SIZE)
        )
        self.previous.grid(row=0, column=1, padx=8)

        self.next = ttk.Button(
            pager, text="Berikutnya", command=lambda: self.load(offset=self.offset + PAGE_SIZE)
        )
        self.next.grid(row=0, column=2)

        self.previous.state(["disabled"])
        self.next.state(["disabled"])

    def on_show(self) -> None:
        """Dipanggil saat navigasi berpindah ke halaman ini."""
        self.load()

    def _on_filter_type_changed(self) -> None:
        """Mengatur tampilan input saat tipe filter diubah."""
        mode = self.filter_type.get()
        if mode == "Status":
            self.entry_query.grid_remove()
            self.combo_status.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(0, 8))
            self.load(reset=True)
        elif mode == "Semua":
            self.combo_status.grid_remove()
            self.entry_query.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(0, 8))
            self.query_var.set("")
            self.load(reset=True)
        else:
            self.combo_status.grid_remove()
            self.entry_query.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(0, 8))
            if mode != self._filter_mode:
                self.query_var.set("")
            self.entry_query.focus_set()

    def load(self, *, reset: bool = False, offset: int | None = None) -> None:
        """Memuat data booking dengan pola Fetch PAGE_SIZE + 1 dan penanganan halaman kosong."""
        if self.app.tasks.busy:
            return

        mode = self.filter_type.get() if reset else self._filter_mode
        query = self._filter_query
        if reset:
            variable = self.status_var if mode == "Status" else self.query_var
            query = variable.get().strip()
        target_offset = 0 if reset else self.offset if offset is None else max(0, offset)

        if mode == "ID Pelanggan" and query:
            try:
                customer_id = validate_id(int(query))
            except (ValueError, ValidationError):
                messagebox.showerror(
                    "Input tidak valid",
                    "ID Pelanggan harus berupa bilangan bulat positif.",
                    parent=self,
                )
                return
        elif mode == "ID" and query:
            try:
                booking_id = validate_id(int(query))
            except (ValueError, ValidationError):
                messagebox.showerror(
                    "Input tidak valid",
                    "ID Booking harus berupa bilangan bulat positif.",
                    parent=self,
                )
                return
        else:
            customer_id = None
            booking_id = None

        def work() -> list[Booking]:
            if mode == "Status":
                try:
                    return self.service.list_by_status(
                        status=query, limit=PAGE_SIZE + 1, offset=target_offset
                    )
                except (ValueError, ValidationError):
                    return []
            if mode == "Kode Booking" and query:
                try:
                    detail = self.service.get_by_code(query)
                    return [detail.booking]
                except NotFoundError:
                    return []
            if mode == "ID Pelanggan" and customer_id is not None:
                return self.service.list_by_customer(
                    customer_id, limit=PAGE_SIZE + 1, offset=target_offset
                )
            if mode == "ID" and booking_id is not None:
                try:
                    detail = self.service.get_detail(booking_id)
                    return [detail.booking]
                except NotFoundError:
                    return []
            return self.service.list(limit=PAGE_SIZE + 1, offset=target_offset)

        def show(rows: list[Booking]) -> None:
            if not rows and target_offset > 0:
                self.summary.set(
                    "Halaman ini kosong karena data telah berubah. Memuat halaman sebelumnya…"
                )
                self.load(offset=max(0, target_offset - PAGE_SIZE))
                return

            self.offset = target_offset
            self._filter_mode = mode
            self._filter_query = query
            self._rows = {b.id: b for b in rows[:PAGE_SIZE]}

            self.table.tree.delete(*self.table.tree.get_children())
            for b in self._rows.values():
                self.table.tree.insert(
                    "",
                    "end",
                    iid=str(b.id),
                    values=(
                        b.booking_id,
                        b.booking_code,
                        customer_label(b.customer_id),
                        f"Rp {b.total_amount:,.2f}",
                        b.status.value,
                        format_wib(b.expires_at),
                    ),
                )

            self.previous.state(["!disabled"] if target_offset > 0 else ["disabled"])
            self.next.state(["!disabled"] if len(rows) > PAGE_SIZE else ["disabled"])

            if self._rows:
                start_idx = target_offset + 1
                end_idx = target_offset + len(self._rows)
                page_num = target_offset // PAGE_SIZE + 1
                self.summary.set(f"Pemesanan {start_idx}–{end_idx}  •  Halaman {page_num}")
            else:
                self.summary.set("Tidak ada data pemesanan.")

            self._update_action_button_states()

        self.app.tasks.submit(work, show)

    def reset_search(self) -> None:
        """Mereset toolbar filter dan memuat ulang data default."""
        if not self.app.tasks.busy:
            self.filter_type.set("Semua")
            self.query_var.set("")
            self.status_var.set("PENDING")
            self._on_filter_type_changed()

    def selected_booking(self) -> Booking | None:
        """Mengambil data model booking yang sedang dipilih pada tabel."""
        if self.app.tasks.busy:
            return None
        selection = self.table.tree.selection()
        if not selection:
            messagebox.showinfo(
                "Pilih Pemesanan", "Pilih salah satu baris booking pada tabel.", parent=self
            )
            return None
        return self._rows.get(int(selection[0]))

    def _update_action_button_states(self) -> None:
        """Memperbarui status tombol aksi berdasarkan booking yang dipilih."""
        selection = self.table.tree.selection()
        if not selection:
            self.btn_pay.state(["disabled"])
            self.btn_cancel.state(["disabled"])
            self.btn_expire.state(["disabled"])
            return

        booking = self._rows.get(int(selection[0]))
        if booking is None:
            self.btn_pay.state(["disabled"])
            self.btn_cancel.state(["disabled"])
            self.btn_expire.state(["disabled"])
            return

        can_pay = booking.status == BookingStatus.PENDING and not is_booking_expired(
            booking.expires_at
        )
        self.btn_pay.state(["!disabled"] if can_pay else ["disabled"])
        if booking.status == BookingStatus.PENDING:
            self.btn_cancel.state(["!disabled"])
            if is_booking_expired(booking.expires_at):
                self.btn_expire.state(["!disabled"])
            else:
                self.btn_expire.state(["disabled"])
        else:
            self.btn_cancel.state(["disabled"])
            self.btn_expire.state(["disabled"])

    def show_detail(self) -> None:
        """Membuka dialog modal rincian booking dan tiket."""
        booking = self.selected_booking()
        if booking is None:
            return

        booking_id = booking.booking_id

        def work() -> BookingWithTickets:
            return self.service.get_detail(booking_id)

        def on_success(detail: BookingWithTickets) -> None:
            BookingDetailDialog(self, detail)

        self.app.tasks.submit(work, on_success)

    def cancel_selected(self) -> None:
        """Membatalkan reservasi booking yang sedang dipilih."""
        booking = self.selected_booking()
        if booking is None:
            return

        if booking.status != BookingStatus.PENDING:
            messagebox.showerror(
                "Pembatalan Ditolak",
                "Hanya booking PENDING yang dapat dibatalkan "
                f"(status saat ini: {booking.status.value}).",
                parent=self,
            )
            return

        if not messagebox.askyesno(
            "Konfirmasi Pembatalan",
            f"Yakin ingin membatalkan booking '{booking.booking_code}'?\n"
            "Kursi yang telah dipesan akan dibebaskan kembali.",
            parent=self,
        ):
            return

        booking_id = booking.booking_id

        def work() -> BookingWithTickets:
            return self.service.cancel_reservation(booking_id)

        def on_success(detail: BookingWithTickets) -> None:
            messagebox.showinfo(
                "Pembatalan Berhasil",
                f"Booking '{detail.booking.booking_code}' berhasil dibatalkan.",
                parent=self,
            )
            self.load()

        self.app.tasks.submit(work, on_success)

    def expire_selected(self) -> None:
        """Mengubah status booking PENDING yang telah kedaluwarsa menjadi EXPIRED."""
        booking = self.selected_booking()
        if booking is None:
            return

        if not is_booking_expired(booking.expires_at):
            messagebox.showinfo(
                "Belum Kedaluwarsa",
                f"Booking '{booking.booking_code}' belum melewati batas waktu hold.",
                parent=self,
            )
            return

        booking_id = booking.booking_id

        def work() -> BookingWithTickets:
            return self.service.expire_booking(booking_id)

        def on_success(detail: BookingWithTickets) -> None:
            messagebox.showinfo(
                "Status Diperbarui",
                f"Booking '{detail.booking.booking_code}' telah ditandai EXPIRED.",
                parent=self,
            )
            self.load()

        self.app.tasks.submit(work, on_success)

    def expire_stale_batch(self) -> None:
        """Proses hingga 100 booking kedaluwarsa."""

        def work() -> int:
            return self.service.expire_stale_bookings(limit=100)

        def on_success(count: int) -> None:
            messagebox.showinfo(
                "Pembersihan Kedaluwarsa",
                f"Berhasil menandai {count} booking kedaluwarsa menjadi EXPIRED.",
                parent=self,
            )
            self.load()

        self.app.tasks.submit(work, on_success)

    def pay_selected(self) -> None:
        booking = self.selected_booking()
        if booking is not None:
            self._open_payment(booking.id)

    def _open_payment(self, booking_id: int) -> None:
        if self.app.can(Permission.PAYMENT):
            PaymentDialog(self, self.app, booking_id, on_close=self.load)

    def new_reservation(self) -> None:
        if self.app.tasks.busy:
            return

        def created(detail: BookingWithTickets, pay_now: bool) -> None:
            if pay_now:
                self._open_payment(detail.id)
                return
            BookingDetailDialog(self, detail)
            self.load()

        CreateReservationDialog(self, self.app, created)
