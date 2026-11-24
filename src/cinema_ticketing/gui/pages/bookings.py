"""Desktop GUI Tkinter + ttk untuk modul Booking & Ticket."""

import tkinter as tk
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from tkinter import messagebox, ttk

from cinema_ticketing.core.enums import BookingStatus
from cinema_ticketing.core.exceptions import NotFoundError, ValidationError
from cinema_ticketing.gui.components.seat_map import SeatMap
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.gui.theme import ACCENT
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets
from cinema_ticketing.modules.bookings.service import BookingService, TicketService
from cinema_ticketing.modules.bookings.validators import (
    DEFAULT_EXPIRATION_MINUTES,
    MAX_SEATS_PER_BOOKING,
    validate_booking_code,
    validate_expiration_minutes,
)
from cinema_ticketing.modules.cinemas.models import Studio
from cinema_ticketing.modules.cinemas.service import StudioService
from cinema_ticketing.modules.customers.models import Customer
from cinema_ticketing.modules.customers.service import CustomerService
from cinema_ticketing.modules.customers.validators import validate_id
from cinema_ticketing.modules.movies.models import Movie, Showtime, ShowtimeSeatAvailability
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService

PAGE_SIZE = 25
WIB = timezone(timedelta(hours=7), "WIB")
SEARCH_MODES = ["Semua", "ID", "Kode Booking", "ID Cust", "Status"]
STATUS_OPTIONS = ["PENDING", "PAID", "CANCELLED", "EXPIRED"]


def is_booking_expired(expires_at: datetime, reference_time: datetime | None = None) -> bool:
    """Memeriksa apakah waktu kedaluwarsa telah terlampaui dengan normalisasi timezone-aware."""
    now = reference_time or datetime.now(UTC)
    dt_expires = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=UTC)
    dt_now = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    return dt_expires <= dt_now


def format_wib(dt: datetime | None) -> str:
    """Format waktu ke representasi lokal WIB (UTC+7)."""
    if dt is None:
        return "—"
    aware_dt = dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    return aware_dt.astimezone(WIB).strftime("%Y-%m-%d %H:%M WIB")


class BookingDetailDialog(tk.Toplevel):
    """Dialog modal rincian booking dan tiket (subclass tk.Toplevel).

    Menerima agregat BookingWithTickets untuk menampilkan informasi transaksi dan tabel tiket.
    """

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
                ("ID Pelanggan", str(booking.customer_id)),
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
    """Dialog modal pembuatan reservasi tiket (Inheritance dari tk.Toplevel).

    Menerapkan Komposisi (Composition) dengan SeatMap dan integrasi multi-Service
    (BookingService, CustomerService, MovieService, StudioService, ShowtimeService).
    """

    def __init__(
        self,
        parent,
        app,
        on_created: Callable[[BookingWithTickets], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.on_created = on_created
        self.booking_service = BookingService(app.database)
        self.customer_service = CustomerService(app.database)
        self.movie_service = MovieService(app.database)
        self.studio_service = StudioService(app.database)
        self.showtime_service = ShowtimeService(app.database)

        self._recent_customers: list[Customer] = []
        self._customer_cache: dict[str, Customer] = {}
        self._movie_options: dict[str, Movie] = {}
        self._studios_map: dict[int, Studio] = {}
        self._showtime_options: dict[str, Showtime] = {}
        self._email_timer: str | None = None

        self._current_customer: Customer | None = None
        self._current_showtime: Showtime | None = None
        self._current_availability: ShowtimeSeatAvailability | None = None

        self.title("Pemesanan Tiket Baru")
        self.geometry("920x780")
        self.minsize(820, 700)
        self.transient(parent)
        self.grab_set()

        container = ttk.Frame(self, padding=20)
        container.pack(fill="both", expand=True)

        ttk.Label(container, text="Pemesanan Tiket Baru", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text=(
                "Pilih email pelanggan, pilih film & jadwal tayang mendatang, "
                "lalu tentukan 1–10 kursi pada denah studio."
            ),
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(4, 14))

        # Form Pelanggan & Cascading Jadwal
        form_frame = ttk.LabelFrame(
            container, text="Data Pelanggan & Jadwal Penayangan", padding=12
        )
        form_frame.pack(fill="x", pady=(0, 10))
        form_frame.columnconfigure(1, weight=1)

        # 1. Baris Email Pelanggan (Dropdown 5 user terbaru + as-you-type search)
        ttk.Label(form_frame, text="Email User:").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=4
        )
        self.email_var = tk.StringVar()
        self.combo_email = ttk.Combobox(
            form_frame,
            textvariable=self.email_var,
            width=36,
        )
        self.combo_email.grid(row=0, column=1, sticky="w", padx=(0, 12), pady=4)
        self.combo_email.bind("<KeyRelease>", self._on_email_key_release)
        self.combo_email.bind("<<ComboboxSelected>>", self._on_email_selected)
        self.combo_email.bind("<FocusOut>", self._on_email_selected)
        self.combo_email.bind("<Return>", self._on_email_selected)

        self.customer_status_var = tk.StringVar(value="Memuat daftar pelanggan...")
        lbl_cust_status = ttk.Label(
            form_frame, textvariable=self.customer_status_var, style="Subtitle.TLabel"
        )
        lbl_cust_status.grid(row=0, column=2, sticky="w", pady=4)

        # 2. Baris Nama Film
        ttk.Label(form_frame, text="Nama Film:").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=4
        )
        self.movie_var = tk.StringVar()
        self.combo_movie = ttk.Combobox(
            form_frame,
            textvariable=self.movie_var,
            state="readonly",
            width=36,
        )
        self.combo_movie.grid(row=1, column=1, sticky="w", padx=(0, 12), pady=4)
        self.combo_movie.bind("<<ComboboxSelected>>", self._on_movie_selected)

        self.movie_status_var = tk.StringVar(value="")
        lbl_movie_status = ttk.Label(
            form_frame, textvariable=self.movie_status_var, style="Subtitle.TLabel"
        )
        lbl_movie_status.grid(row=1, column=2, sticky="w", pady=4)

        # 3. Baris Studio & Waktu Mulai (Disabled sebelum film dipilih)
        ttk.Label(form_frame, text="Studio & Waktu Mulai:").grid(
            row=2, column=0, sticky="w", padx=(0, 8), pady=4
        )
        self.showtime_var = tk.StringVar()
        self.combo_showtime = ttk.Combobox(
            form_frame,
            textvariable=self.showtime_var,
            state="disabled",
            width=48,
        )
        self.combo_showtime.grid(row=2, column=1, sticky="w", padx=(0, 12), pady=4)
        self.combo_showtime.bind("<<ComboboxSelected>>", self._on_showtime_selected)

        self.showtime_status_var = tk.StringVar(value="Pilih film terlebih dahulu")
        lbl_show_status = ttk.Label(
            form_frame, textvariable=self.showtime_status_var, style="Subtitle.TLabel"
        )
        lbl_show_status.grid(row=2, column=2, sticky="w", pady=4)

        # Ringkasan Estimasi & Opsi
        self.selection_summary_var = tk.StringVar(
            value="Kursi Dipilih: Belum ada (0 kursi)  •  Estimasi Total: Rp 0.00"
        )

        # Denah Kursi via SeatMap
        seat_frame = ttk.LabelFrame(container, text="Denah Kursi Studio", padding=8)
        seat_frame.pack(fill="both", expand=True, pady=(0, 10))

        self.seat_map = SeatMap(
            seat_frame,
            selectable=True,
            on_selection_change=self._on_seats_selected,
        )
        self.seat_map.pack(fill="both", expand=True)

        bottom_frame = ttk.Frame(container)
        bottom_frame.pack(fill="x", pady=(0, 10))
        bottom_frame.columnconfigure(0, weight=1)

        ttk.Label(
            bottom_frame,
            textvariable=self.selection_summary_var,
            font=("DejaVu Sans", 10, "bold"),
            foreground=ACCENT,
        ).grid(row=0, column=0, sticky="w", pady=(0, 6), columnspan=4)

        # Opsi Durasi & Kode Booking
        ttk.Label(bottom_frame, text="Hold (Menit):").grid(row=1, column=0, sticky="w", padx=(0, 4))
        self.expires_in_var = tk.StringVar(value=str(DEFAULT_EXPIRATION_MINUTES))
        ttk.Entry(bottom_frame, textvariable=self.expires_in_var, width=6).grid(
            row=1, column=1, sticky="w", padx=(0, 16)
        )

        ttk.Label(bottom_frame, text="Kode Booking (Opsional):").grid(
            row=1, column=2, sticky="w", padx=(0, 4)
        )
        self.booking_code_var = tk.StringVar()
        ttk.Entry(bottom_frame, textvariable=self.booking_code_var, width=18).grid(
            row=1, column=3, sticky="w"
        )

        # Footer tombol aksi
        btn_bar = ttk.Frame(container)
        btn_bar.pack(fill="x")
        ttk.Button(btn_bar, text="Batal", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(
            btn_bar,
            text="Proses Reservasi",
            style="Accent.TButton",
            command=self._process_reservation,
        ).pack(side="right")

        self._load_initial_data()

    def destroy(self) -> None:
        """Membersihkan timer debouncing sebelum menutup window dialog."""
        if self._email_timer is not None:
            try:
                self.after_cancel(self._email_timer)
            except Exception:
                pass
            self._email_timer = None
        super().destroy()

    def _load_initial_data(self) -> None:
        """Memuat data awal pelanggan terbaru, film aktif, dan studio secara asynchronous."""
        if self.app.tasks.busy:
            return

        def work() -> tuple[list[Customer], list[Movie], list[Studio]]:
            recent = self.customer_service.list_recent(limit=5, active_only=True)
            movies = self.movie_service.list_active(limit=100)
            studios = self.studio_service.list(limit=500)
            return recent, movies, studios

        def on_success(result: tuple[list[Customer], list[Movie], list[Studio]]) -> None:
            recent, movies, studios = result
            self._recent_customers = recent
            for cust in recent:
                self._customer_cache[cust.email.lower()] = cust
            self.combo_email["values"] = [c.email for c in recent]
            if recent:
                self.customer_status_var.set("Pilih dari 5 user terbaru atau ketik email")
            else:
                self.customer_status_var.set("Ketik email pelanggan")

            self._studios_map = {s.studio_id: s for s in studios}
            self._movie_options = {m.title: m for m in movies}
            movie_titles = sorted(self._movie_options.keys())
            self.combo_movie["values"] = movie_titles
            if movie_titles:
                self.movie_status_var.set(f"Tersedia {len(movie_titles)} film")
            else:
                self.movie_status_var.set("Tidak ada film aktif")

        self.app.tasks.submit(work, on_success)

    def _on_email_key_release(self, event=None) -> None:
        """Debounce pencarian as-you-type untuk email pengguna."""
        if event and event.keysym in ("Up", "Down", "Return", "Tab", "Escape"):
            return
        if self._email_timer is not None:
            try:
                self.after_cancel(self._email_timer)
            except Exception:
                pass
        self._email_timer = self.after(200, self._do_email_search)

    def _do_email_search(self) -> None:
        """Eksekusi pencarian email saat pengguna mengetik."""
        self._email_timer = None
        query = self.email_var.get().strip()
        if not query:
            self.combo_email["values"] = [c.email for c in self._recent_customers]
            self._current_customer = None
            self.customer_status_var.set("Pilih dari 5 user terbaru atau ketik email")
            return

        if query.lower() in self._customer_cache:
            self._set_customer_selected(self._customer_cache[query.lower()])

        def work() -> list[Customer]:
            return self.customer_service.search(query, limit=5, active=True)

        def on_success(customers: list[Customer]) -> None:
            for c in customers:
                self._customer_cache[c.email.lower()] = c
            email_list = [c.email for c in customers]
            self.combo_email["values"] = email_list
            matched = next((c for c in customers if c.email.lower() == query.lower()), None)
            if matched:
                self._set_customer_selected(matched)
            elif email_list:
                self.customer_status_var.set(f"Ditemukan {len(email_list)} email cocok")
            else:
                self.customer_status_var.set("Email tidak ditemukan")

        self.app.tasks.submit(work, on_success)

    def _on_email_selected(self, event=None) -> None:
        """Handler saat email dipilih dari dropdown atau selesai diketik."""
        email = self.email_var.get().strip()
        if not email:
            self._current_customer = None
            self.customer_status_var.set("Pilih atau ketik email pelanggan")
            return

        if email.lower() in self._customer_cache:
            self._set_customer_selected(self._customer_cache[email.lower()])
            return

        def work() -> Customer | None:
            return self.customer_service.find_by_email(email)

        def on_success(cust: Customer | None) -> None:
            if cust:
                self._customer_cache[cust.email.lower()] = cust
                self._set_customer_selected(cust)
            else:
                self._current_customer = None
                self.customer_status_var.set("✗ Pelanggan tidak ditemukan")

        self.app.tasks.submit(work, on_success)

    def _set_customer_selected(self, customer: Customer) -> None:
        """Mengatur pelanggan terpilih dan memperbarui badge status."""
        self._current_customer = customer
        if not getattr(customer, "is_active", True):
            self.customer_status_var.set(f"✗ {customer.username} [Nonaktif]")
        else:
            self.customer_status_var.set(f"✓ {customer.username} [Aktif]")

    def _on_movie_selected(self, event=None) -> None:
        """Handler saat film dipilih; mereset dan memuat jadwal penayangan yang valid."""
        title = self.movie_var.get()
        movie = self._movie_options.get(title)
        if not movie:
            self.combo_showtime.configure(state="disabled", values=[])
            self.showtime_var.set("")
            self._current_showtime = None
            self.showtime_status_var.set("Pilih film terlebih dahulu")
            self.seat_map.clear("Pilih film dan jadwal untuk melihat denah kursi.")
            self._update_estimate()
            return

        self.showtime_var.set("")
        self._current_showtime = None
        self._showtime_options.clear()
        self.combo_showtime.configure(state="disabled", values=[])
        self.showtime_status_var.set("Memuat jadwal penayangan...")
        self.seat_map.clear("Pilih jadwal penayangan untuk melihat denah kursi.")
        self._update_estimate()

        def work() -> list[Showtime]:
            return self.showtime_service.list_upcoming(movie_id=movie.movie_id, limit=100)

        def on_success(showtimes: list[Showtime]) -> None:
            if not showtimes:
                self.combo_showtime.configure(state="disabled", values=[])
                self.showtime_status_var.set("Tidak ada jadwal mendatang untuk film ini")
                return

            options: dict[str, Showtime] = {}
            for st in showtimes:
                studio = self._studios_map.get(st.studio_id)
                studio_name = studio.studio_name if studio else f"Studio {st.studio_id}"
                st_type = ""
                if studio:
                    st_type = getattr(studio.studio_type, "value", str(studio.studio_type))
                type_label = f" ({st_type})" if st_type else ""
                label = (
                    f"{studio_name}{type_label} • {format_wib(st.starts_at)} • "
                    f"Rp {st.base_price:,.2f}"
                )
                options[label] = st

            self._showtime_options = options
            labels = list(options.keys())
            self.combo_showtime.configure(state="readonly", values=labels)
            self.showtime_status_var.set(f"Tersedia {len(labels)} jadwal penayangan")

        self.app.tasks.submit(work, on_success)

    def _on_showtime_selected(self, event=None) -> None:
        """Handler saat jadwal penayangan dipilih; memuat denah kursi studio."""
        label = self.showtime_var.get()
        showtime = self._showtime_options.get(label)
        if not showtime:
            return

        self._current_showtime = showtime
        self.seat_map.clear("Memuat ketersediaan kursi...")
        self.showtime_status_var.set(f"Memuat kursi {label}...")

        def work() -> ShowtimeSeatAvailability:
            return self.showtime_service.get_seat_availability(showtime.showtime_id)

        def on_success(availability: ShowtimeSeatAvailability) -> None:
            self._current_availability = availability
            self.seat_map.set_availability(availability)
            self._update_estimate()
            self.showtime_status_var.set(f"✓ {label}")

        self.app.tasks.submit(work, on_success)

    def _on_seats_selected(self, selected_ids: list[int]) -> None:
        """Callback ketika seleksi kursi pada SeatMap berubah."""
        if not hasattr(self, "seat_map"):
            return
        if len(selected_ids) > MAX_SEATS_PER_BOOKING:
            messagebox.showwarning(
                "Batas Kursi",
                f"Maksimal pemesanan adalah {MAX_SEATS_PER_BOOKING} kursi per transaksi.",
                parent=self,
            )
            # Batalkan pilihan kursi terakhir yang melampaui kuota
            if selected_ids:
                extra_sid = selected_ids[-1]
                if extra_sid in self.seat_map._seat_buttons:
                    self.seat_map._seat_buttons[extra_sid].invoke()
        self._update_estimate()

    def _update_estimate(self) -> None:
        """Memperbarui estimasi total biaya tampilan GUI."""
        if not hasattr(self, "seat_map") or not hasattr(self, "selection_summary_var"):
            return
        labels = self.seat_map.selected_labels()
        seat_ids = self.seat_map.selected_seat_ids()
        count = len(seat_ids)
        price = self._current_showtime.base_price if self._current_showtime else Decimal("0")
        total_estimate = price * Decimal(count)
        label_text = ", ".join(labels) if labels else "Belum ada"
        self.selection_summary_var.set(
            f"Kursi Dipilih: {label_text} ({count} kursi)  •  "
            f"Estimasi Total: Rp {total_estimate:,.2f}"
        )

    def _process_reservation(self) -> None:
        """Validasi form dan pengiriman transaksi reservasi atomik ke database."""
        if self.app.tasks.busy:
            return

        email = self.email_var.get().strip()
        if not email:
            messagebox.showerror(
                "Input tidak valid",
                "Email pengguna harus diisi atau dipilih dari daftar.",
                parent=self,
            )
            return

        if self._current_customer is None or self._current_customer.email.lower() != email.lower():
            if email.lower() in self._customer_cache:
                self._current_customer = self._customer_cache[email.lower()]
            else:
                try:
                    found = self.customer_service.find_by_email(email)
                    if found:
                        self._customer_cache[email.lower()] = found
                        self._current_customer = found
                    else:
                        messagebox.showerror(
                            "Pelanggan tidak ditemukan",
                            f"Pengguna dengan email '{email}' tidak ditemukan.",
                            parent=self,
                        )
                        return
                except Exception as exc:
                    messagebox.showerror(
                        "Error", f"Gagal memvalidasi pelanggan: {exc}", parent=self
                    )
                    return

        if not getattr(self._current_customer, "is_active", True):
            messagebox.showerror(
                "Pelanggan Nonaktif",
                "Pengguna yang dipilih berstatus nonaktif dan tidak dapat membuat reservasi.",
                parent=self,
            )
            return

        if not self._current_showtime:
            messagebox.showerror(
                "Jadwal Belum Dipilih",
                "Pilih nama film dan jadwal penayangan studio terlebih dahulu.",
                parent=self,
            )
            return

        selected_seats = self.seat_map.selected_seat_ids()
        if not selected_seats:
            messagebox.showerror(
                "Pilihan Kursi Kosong",
                "Pilih minimal 1 kursi pada denah studio sebelum memproses reservasi.",
                parent=self,
            )
            return

        if len(selected_seats) > MAX_SEATS_PER_BOOKING:
            messagebox.showerror(
                "Kuota Terlampaui",
                f"Maksimal pemesanan adalah {MAX_SEATS_PER_BOOKING} kursi.",
                parent=self,
            )
            return

        exp_val = self.expires_in_var.get().strip()
        try:
            expires_min = validate_expiration_minutes(int(exp_val))
        except (ValueError, ValidationError) as exc:
            messagebox.showerror("Durasi tidak valid", str(exc), parent=self)
            return

        code_val = self.booking_code_var.get().strip()
        booking_code = None
        if code_val:
            try:
                booking_code = validate_booking_code(code_val)
            except ValidationError as exc:
                messagebox.showerror("Kode Booking tidak valid", str(exc), parent=self)
                return

        cid = self._current_customer.customer_id
        sid = self._current_showtime.showtime_id

        def work() -> BookingWithTickets:
            return self.booking_service.create_reservation(
                customer_id=cid,
                showtime_id=sid,
                seat_ids=selected_seats,
                expires_in_minutes=expires_min,
                booking_code=booking_code,
            )

        def on_success(result: BookingWithTickets) -> None:
            messagebox.showinfo(
                "Reservasi Berhasil",
                f"Pemesanan tiket berhasil dibuat!\n\n"
                f"Kode Booking: {result.booking.booking_code}\n"
                f"Total Biaya Resmi: Rp {result.booking.total_amount:,.2f}\n"
                f"Batas Waktu Hold: {format_wib(result.booking.expires_at)}\n"
                f"Jumlah Tiket: {len(result.tickets)} tiket",
                parent=self,
            )
            if self.on_created is not None:
                self.on_created(result)
            self.destroy()

        self.app.tasks.submit(work, on_success)


class BookingsPage(ttk.Frame):
    """Halaman riwayat pemesanan tiket bioskop (subclass ttk.Frame).

    Mengenkapsulasi navigasi pagination, pencarian, aksi pembatalan, dan integrasi TaskRunner.
    """

    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=28)
        self.app = app
        self.service = BookingService(app.database)
        self.tickets = TicketService(app.database)

        self._loaded = False
        self.offset = 0
        self._filter_mode = "Semua"
        self._filter_query = ""
        self._rows: dict[int, Booking] = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        ttk.Label(self, text="Booking & Tiket", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            self,
            text="Riwayat pemesanan tiket, status kedaluwarsa, dan pembatalan reservasi.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(6, 20))

        # Toolbar pencarian deterministik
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

        ttk.Button(
            toolbar,
            text="Bersihkan Kedaluwarsa",
            command=self.expire_stale_batch,
        ).grid(row=0, column=6, padx=(16, 8))

        ttk.Button(
            toolbar,
            text="+ Reservasi Baru",
            style="Accent.TButton",
            command=self.new_reservation,
        ).grid(row=0, column=7)

        # Tabel riwayat booking
        self.table = DataTable(
            self,
            [
                ("id", "ID", 60),
                ("code", "Kode Booking", 180),
                ("customer", "ID Cust", 80),
                ("amount", "Total Biaya", 140),
                ("status", "Status", 110),
                ("expires", "Batas Waktu (WIB)", 190),
            ],
        )
        self.table.grid(row=3, column=0, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _: self.show_detail())
        self.table.tree.bind("<Return>", lambda _: self.show_detail())
        self.table.tree.bind("<<TreeviewSelect>>", lambda _: self._update_action_button_states())

        # Tombol aksi baris bawah
        actions = ttk.Frame(self)
        actions.grid(row=4, column=0, sticky="ew", pady=12)

        ttk.Button(actions, text="Detail & Tiket", command=self.show_detail).pack(
            side="left", padx=(0, 8)
        )
        self.btn_cancel = ttk.Button(
            actions, text="Batalkan Reservasi", command=self.cancel_selected
        )
        self.btn_cancel.pack(side="left", padx=(0, 8))
        self.btn_cancel.state(["disabled"])

        self.btn_expire = ttk.Button(actions, text="Kedaluwarsakan", command=self.expire_selected)
        self.btn_expire.pack(side="left")
        self.btn_expire.state(["disabled"])

        # Pager navigasi halaman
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
        if not self._loaded:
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
            self.entry_query.focus_set()

    def load(self, *, reset: bool = False, offset: int | None = None) -> None:
        """Memuat data booking dengan pola Fetch PAGE_SIZE + 1 dan penanganan halaman kosong."""
        if self.app.tasks.busy:
            return

        mode = self.filter_type.get()
        raw_query = self.query_var.get().strip()
        status_val = self.status_var.get().strip()
        query = status_val if mode == "Status" else raw_query if reset else self._filter_query
        target_offset = 0 if reset else self.offset if offset is None else max(0, offset)

        # Pre-validasi input sebelum query ke database
        if mode == "ID Cust" and query:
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
            if mode == "ID Cust" and customer_id is not None:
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
            # Edge Case Paginasi: Halaman target kosong padahal target_offset > 0
            if not rows and target_offset > 0:
                self.summary.set(
                    "Halaman ini kosong karena data telah berubah. Memuat halaman sebelumnya…"
                )
                self.load(offset=max(0, target_offset - PAGE_SIZE))
                return

            self._loaded = True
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
                        b.customer_id,
                        f"Rp {b.total_amount:,.2f}",
                        b.status.value,
                        format_wib(b.expires_at),
                    ),
                )

            # Pengaturan tombol pager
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
            self.btn_cancel.state(["disabled"])
            self.btn_expire.state(["disabled"])
            return

        booking = self._rows.get(int(selection[0]))
        if booking is None:
            self.btn_cancel.state(["disabled"])
            self.btn_expire.state(["disabled"])
            return

        # Tombol Batalkan hanya aktif jika status PENDING
        if booking.status == BookingStatus.PENDING:
            self.btn_cancel.state(["!disabled"])
            # Tombol Kedaluwarsakan hanya aktif jika PENDING dan waktu hold sudah terlewati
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
        """Menjalankan batch cleaner untuk seluruh booking PENDING yang kedaluwarsa."""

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

    def new_reservation(self) -> None:
        """Membuka dialog pembuatan reservasi tiket baru terintegrasi SeatMap."""
        CreateReservationDialog(self, self.app, lambda _: self.load(reset=True))
