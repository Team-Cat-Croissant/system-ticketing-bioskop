"""Halaman Booking & Tiket: riwayat transaksi, pencarian, detail, cancel, dan expiry."""

import tkinter as tk
from datetime import UTC, datetime, timedelta, timezone
from tkinter import messagebox, ttk

from cinema_ticketing.core.enums import BookingStatus
from cinema_ticketing.core.exceptions import NotFoundError, ValidationError
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets
from cinema_ticketing.modules.bookings.service import BookingService, TicketService
from cinema_ticketing.modules.customers.validators import validate_id

PAGE_SIZE = 25
WIB = timezone(timedelta(hours=7), "WIB")
SEARCH_MODES = ["Semua", "Kode Booking", "ID Pelanggan", "ID Booking"]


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
    """Dialog modal menampilkan rincian booking dan daftar tiket di dalamnya."""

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


class BookingsPage(ttk.Frame):
    """Halaman utama pengelolaan riwayat pemesanan tiket bioskop."""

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
        """Mengatur placeholder atau fokus saat tipe filter diubah."""
        mode = self.filter_type.get()
        if mode == "Semua":
            self.query_var.set("")
            self.load(reset=True)

    def load(self, *, reset: bool = False, offset: int | None = None) -> None:
        """Memuat data booking dengan pola Fetch PAGE_SIZE + 1 dan penanganan halaman kosong."""
        if self.app.tasks.busy:
            return

        mode = self.filter_type.get()
        raw_query = self.query_var.get().strip()
        query = raw_query if reset else self._filter_query
        target_offset = 0 if reset else self.offset if offset is None else max(0, offset)

        # Pre-validasi input sebelum query ke database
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
        elif mode == "ID Booking" and query:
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
            if mode == "ID Booking" and booking_id is not None:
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
            self.load(reset=True)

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
        """Akan dihubungkan dengan CreateReservationDialog pada Commit 2."""
        messagebox.showinfo(
            "Reservasi Tiket",
            "Dialog reservasi tiket interaktif sedang dipersiapkan.",
            parent=self,
        )
