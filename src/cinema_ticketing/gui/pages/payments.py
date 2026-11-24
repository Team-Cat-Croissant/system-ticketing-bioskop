"""Halaman simulasi pembayaran dan riwayat percobaan pembayaran."""

import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.gui import customer_label, format_wib
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.modules.bookings.models import Booking
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.customers.validators import validate_id
from cinema_ticketing.modules.payments.models import Payment, PaymentResult
from cinema_ticketing.modules.payments.service import PaymentService

PAGE_SIZE = 25


def parse_booking_id(value: str) -> int:
    try:
        return validate_id(int(value.strip()))
    except ValueError as exc:
        raise ValidationError("ID booking harus berupa bilangan bulat positif.") from exc


class PaymentsPage(ttk.Frame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=28)
        self.app = app
        self.service = PaymentService(app.database)
        self._booking_id: int | None = None
        self.offset = 0
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)
        ttk.Label(self, text="Pembayaran", style="Title.TLabel").grid(row=0, sticky="w")
        ttk.Label(
            self,
            text="Simulasi sukses/gagal, retry, dan riwayat pembayaran.",
            style="Subtitle.TLabel",
        ).grid(row=1, sticky="w", pady=(6, 20))
        toolbar = ttk.Frame(self)
        toolbar.grid(row=2, sticky="ew")
        toolbar.columnconfigure(1, weight=1)
        ttk.Label(toolbar, text="ID booking").grid(row=0, column=0, padx=(0, 8))
        self.booking_filter = tk.StringVar()
        entry = ttk.Entry(toolbar, textvariable=self.booking_filter, width=16)
        entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        entry.bind("<Return>", lambda _: self.load(reset=True))
        ttk.Button(toolbar, text="Cari riwayat", command=lambda: self.load(reset=True)).grid(
            row=0, column=2
        )
        ttk.Button(toolbar, text="Semua", command=self.reset_filter).grid(row=0, column=3, padx=8)
        ttk.Button(toolbar, text="Muat ulang", command=self.load).grid(row=0, column=4)
        ttk.Button(
            toolbar, text="+ Pembayaran", style="Accent.TButton", command=self.new_payment
        ).grid(row=0, column=5, padx=(12, 0))
        ttk.Label(
            self,
            text="Kosongkan ID untuk menampilkan seluruh percobaan pembayaran.",
            style="Subtitle.TLabel",
        ).grid(row=3, sticky="w", pady=(6, 16))
        self.table = DataTable(
            self,
            [
                ("id", "ID", 60),
                ("booking", "Booking", 80),
                ("amount", "Nominal (Rp)", 140),
                ("method", "Metode", 120),
                ("status", "Status", 100),
                ("reference", "Referensi", 250),
            ],
        )
        self.table.grid(row=4, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _: self.show_detail())
        self.table.tree.bind("<Return>", lambda _: self.show_detail())
        actions = ttk.Frame(self)
        actions.grid(row=5, sticky="ew", pady=12)
        ttk.Button(actions, text="Detail pembayaran", command=self.show_detail).pack(side="left")
        ttk.Button(actions, text="Bayar / Retry booking", command=self.retry).pack(
            side="left", padx=8
        )
        pager = ttk.Frame(self)
        pager.grid(row=6, sticky="ew")
        pager.columnconfigure(0, weight=1)
        self.summary = tk.StringVar(value="Belum memuat pembayaran")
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
        self._rows: dict[int, Payment] = {}

    def on_show(self) -> None:
        self.load()

    def load(self, *, reset: bool = False, offset: int | None = None) -> None:
        if self.app.tasks.busy:
            return
        booking_id = self._booking_id
        if reset:
            raw = self.booking_filter.get().strip()
            try:
                booking_id = parse_booking_id(raw) if raw else None
            except ValidationError as exc:
                self.app.show_error(exc)
                return
        target = 0 if reset else self.offset if offset is None else max(0, offset)

        def work():
            if booking_id is not None:
                return self.service.list_by_booking(booking_id, limit=PAGE_SIZE + 1, offset=target)
            return self.service.list(limit=PAGE_SIZE + 1, offset=target)

        def show(rows):
            self._booking_id = booking_id
            self.offset = target
            self._rows = {payment.id: payment for payment in rows[:PAGE_SIZE]}
            self.table.tree.delete(*self.table.tree.get_children())
            for payment in self._rows.values():
                self.table.tree.insert(
                    "",
                    "end",
                    iid=str(payment.id),
                    values=(
                        payment.id,
                        payment.booking_id,
                        f"{payment.amount:,.2f}",
                        payment.payment_method,
                        payment.status.value,
                        payment.provider_reference,
                    ),
                )
            self.previous.state(["!disabled"] if target else ["disabled"])
            self.next.state(["!disabled"] if len(rows) > PAGE_SIZE else ["disabled"])
            scope = f"Booking #{booking_id}" if booking_id is not None else "Semua booking"
            self.summary.set(
                f"{scope} • Halaman {target // PAGE_SIZE + 1} • {len(self._rows)} percobaan"
                if rows
                else f"{scope} • Belum ada percobaan pembayaran pada halaman ini."
            )

        self.app.tasks.submit(work, show)

    def reset_filter(self) -> None:
        if not self.app.tasks.busy:
            self.booking_filter.set("")
            self.load(reset=True)

    def selected(self) -> Payment | None:
        if self.app.tasks.busy:
            return None
        selection = self.table.tree.selection()
        if not selection:
            messagebox.showinfo("Pilih pembayaran", "Pilih satu percobaan pembayaran.", parent=self)
            return None
        return self._rows[int(selection[0])]

    def new_payment(self) -> None:
        if not self.app.tasks.busy:
            self._open_payment(self._booking_id)

    def retry(self) -> None:
        payment = self.selected()
        if payment is not None:
            self._open_payment(payment.booking_id)

    def _open_payment(self, booking_id: int | None) -> None:
        PaymentDialog(self, self.app, booking_id, on_close=lambda: self.load(reset=True))

    def show_detail(self) -> None:
        payment = self.selected()
        if payment is None:
            return

        def show(current):
            messagebox.showinfo(
                f"Pembayaran #{current.id}",
                f"Booking: #{current.booking_id}\n"
                f"Nominal: Rp {current.amount:,.2f}\nMetode: {current.payment_method}\n"
                f"Status: {current.status.value}\nReferensi: {current.provider_reference}\n"
                f"Dibuat: {current.created_at.isoformat(sep=' ', timespec='seconds')}\n"
                f"Dibayar: {current.paid_at.isoformat() if current.paid_at else '—'}",
                parent=self,
            )

        self.app.tasks.submit(lambda: self.service.get(payment.id), show)


class PaymentDialog(tk.Toplevel):
    def __init__(
        self,
        parent,
        app,
        booking_id: int | None = None,
        *,
        on_close: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.bookings = BookingService(app.database)
        self.payments = PaymentService(app.database)
        self.on_close = on_close
        self.booking: Booking | None = None
        self.title("Simulasi Pembayaran")
        self.geometry("650x620")
        self.minsize(620, 580)
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        body = ttk.Frame(self, padding=24)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        ttk.Label(body, text="Simulasi Pembayaran", style="Title.TLabel").grid(
            row=0, columnspan=3, sticky="w", pady=(0, 16)
        )
        ttk.Label(body, text="ID booking").grid(row=1, column=0, sticky="w", padx=(0, 12))
        self.booking_id = tk.StringVar(value=str(booking_id) if booking_id is not None else "")
        self.id_entry = ttk.Entry(body, textvariable=self.booking_id, width=18)
        self.id_entry.grid(row=1, column=1, sticky="ew")
        if booking_id is None:
            self.id_entry.bind("<Return>", lambda _: self.load_booking())
            ttk.Button(body, text="Muat booking", command=self.load_booking).grid(
                row=1, column=2, padx=(8, 0)
            )
        else:
            self.id_entry.state(["readonly"])
        self.booking_summary = tk.StringVar(value="Muat booking untuk melihat nominal dan status.")
        ttk.Label(body, textvariable=self.booking_summary, wraplength=570).grid(
            row=2, columnspan=3, sticky="w", pady=16
        )
        self.amount = tk.StringVar()
        self.method = tk.StringVar(value="CASH")
        self.reference = tk.StringVar()
        self.outcome = tk.StringVar(value="Berhasil")
        for row, label in enumerate(("Nominal (Rp)", "Metode", "Referensi", "Hasil simulasi"), 3):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=8, padx=(0, 12))
        ttk.Entry(body, textvariable=self.amount, state="readonly").grid(
            row=3, column=1, columnspan=2, sticky="ew", pady=8
        )
        ttk.Combobox(
            body,
            textvariable=self.method,
            values=("CASH", "BANK_TRANSFER", "QRIS", "CARD"),
            state="readonly",
        ).grid(row=4, column=1, columnspan=2, sticky="ew", pady=8)
        ttk.Entry(body, textvariable=self.reference).grid(
            row=5, column=1, columnspan=2, sticky="ew", pady=8
        )
        ttk.Combobox(
            body, textvariable=self.outcome, values=("Berhasil", "Gagal"), state="readonly"
        ).grid(row=6, column=1, columnspan=2, sticky="ew", pady=8)
        ttk.Label(
            body,
            text="Referensi kosong dibuat otomatis. Nominal mengikuti total booking.\n"
            "Ini simulasi; tidak menagih uang melalui penyedia pembayaran.",
            style="Subtitle.TLabel",
            wraplength=570,
        ).grid(row=7, columnspan=3, sticky="w", pady=12)
        self.result = tk.StringVar()
        ttk.Label(body, textvariable=self.result, wraplength=570).grid(
            row=8, columnspan=3, sticky="w", pady=8
        )
        actions = ttk.Frame(body)
        actions.grid(row=9, columnspan=3, sticky="e", pady=12)
        ttk.Button(actions, text="Tutup", command=self.close).pack(side="left", padx=8)
        self.submit_button = ttk.Button(
            actions, text="Proses simulasi", style="Accent.TButton", command=self.process
        )
        self.submit_button.pack(side="left")
        self.submit_button.state(["disabled"])
        self.booking_id.trace_add("write", self._invalidate_booking)
        self.bind("<Escape>", lambda _: self.close())
        self.id_entry.focus_set()
        if booking_id is not None:
            self.load_booking()

    def _invalidate_booking(self, *_args) -> None:
        self.booking = None
        self.amount.set("")
        self.booking_summary.set("ID berubah. Muat booking kembali sebelum memproses pembayaran.")
        self.result.set("")
        self.submit_button.state(["disabled"])

    def load_booking(self) -> None:
        if self.app.tasks.busy:
            return
        self._invalidate_booking()
        input_id = self.booking_id.get().strip()
        try:
            booking_id = parse_booking_id(input_id)
        except ValidationError as exc:
            self.app.show_error(exc)
            return

        def show(preview: tuple[Booking, str | None]) -> None:
            booking, reason = preview
            if self.booking_id.get().strip() != input_id:
                return
            self.amount.set(str(booking.total_amount))
            self.booking_summary.set(
                f"{booking.booking_code} • {customer_label(booking.customer_id)} "
                f"• {booking.status.value}\n"
                f"Batas bayar: {format_wib(booking.expires_at)}"
            )
            if reason is None:
                self.booking = booking
                self.submit_button.state(["!disabled"])
            else:
                self.result.set(reason)

        self.app.tasks.submit(lambda: self.bookings.payment_preview(booking_id), show)

    def process(self) -> None:
        if self.app.tasks.busy:
            return
        booking = self.booking
        if booking is None:
            self.app.show_error(ValidationError("Muat booking sebelum memproses pembayaran."))
            return
        method = self.method.get()
        reference = self.reference.get().strip() or None
        simulate_success = self.outcome.get() == "Berhasil"
        if not messagebox.askyesno(
            "Konfirmasi simulasi",
            f"Catat pembayaran {'SUCCESS' if simulate_success else 'FAILED'}\n"
            f"untuk {booking.booking_code} sebesar Rp {booking.total_amount:,.2f}?",
            parent=self,
        ):
            return

        def show(result: PaymentResult):
            ticket_ids = ", ".join(str(ticket.id) for ticket in result.tickets)
            self.booking = result.booking
            self.booking_summary.set(
                f"{result.booking.booking_code} • Status booking: {result.booking.status.value}"
                + (
                    ""
                    if result.is_successful
                    else f"\nBatas bayar: {format_wib(result.booking.expires_at)}"
                )
            )
            self.result.set(
                f"Payment #{result.payment.id}: {result.payment.status.value}\n"
                f"Referensi: {result.payment.provider_reference}\n"
                + (
                    f"Nomor tiket: {ticket_ids}."
                    if result.is_successful
                    else "Percobaan gagal tercatat. Pilih hasil Berhasil untuk mencoba lagi."
                )
            )
            self.reference.set("")
            if result.is_successful:
                self.submit_button.state(["disabled"])
                self.booking = None

        self.app.tasks.submit(
            lambda: self.payments.process_payment(
                booking.id,
                booking.total_amount,
                method,
                provider_reference=reference,
                simulate_success=simulate_success,
            ),
            show,
        )

    def close(self) -> None:
        if not self.app.tasks.busy:
            self.destroy()
            self.on_close()
