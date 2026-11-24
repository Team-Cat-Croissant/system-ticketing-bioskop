"""Direktori pelanggan dan riwayat pemesanan."""

import tkinter as tk
from tkinter import messagebox, ttk

from cinema_ticketing.core.access import Permission
from cinema_ticketing.gui import format_wib
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.modules.bookings.models import Booking
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.customers.models import Customer, CustomerDetail
from cinema_ticketing.modules.customers.service import CustomerService

PAGE_SIZE = 25


class CustomersPage(ttk.Frame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=28)
        self.app = app
        self.service = CustomerService(app.database)
        self.bookings = BookingService(app.database)
        self.offset = 0
        self._query = ""
        self._loaded = False
        self._rows: dict[int, Customer] = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        ttk.Label(self, text="Pelanggan", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            self, text="Kontak pelanggan dan riwayat pemesanan.", style="Subtitle.TLabel"
        ).grid(row=1, column=0, sticky="w", pady=(6, 22))
        toolbar = ttk.Frame(self)
        toolbar.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        toolbar.columnconfigure(0, weight=1)
        self.query = tk.StringVar()
        search = ttk.Entry(toolbar, textvariable=self.query)
        search.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        search.bind("<Return>", lambda _: self.load(reset=True))
        ttk.Button(toolbar, text="Cari", command=lambda: self.load(reset=True)).grid(
            row=0, column=1
        )
        ttk.Button(toolbar, text="Reset", command=self.reset_search).grid(row=0, column=2, padx=8)
        ttk.Button(toolbar, text="Muat ulang", command=self.load).grid(row=0, column=3)
        if self.app.can(Permission.CUSTOMER_WRITE):
            ttk.Button(
                toolbar, text="+ Pelanggan", style="Accent.TButton", command=self.create_customer
            ).grid(row=0, column=4, padx=(16, 0))
        ttk.Label(
            toolbar, text="Cari berdasarkan username atau email.", style="Subtitle.TLabel"
        ).grid(row=1, column=0, columnspan=5, sticky="w", pady=(6, 0))
        self.table = DataTable(
            self,
            [
                ("id", "ID", 60),
                ("username", "Nama / Username", 160),
                ("email", "Email", 240),
                ("phone", "Telepon", 160),
                ("active", "Status", 100),
            ],
        )
        self.table.grid(row=3, column=0, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _: self.open_selected("detail"))
        self.table.tree.bind("<Return>", lambda _: self.open_selected("detail"))
        actions = ttk.Frame(self)
        actions.grid(row=4, column=0, sticky="ew", pady=12)
        for index, (label, command, permission) in enumerate(
            (
                (
                    "Detail & Riwayat",
                    lambda: self.open_selected("detail"),
                    Permission.CUSTOMER_READ,
                ),
                ("Edit", lambda: self.open_selected("edit"), Permission.CUSTOMER_WRITE),
                ("Aktif / Nonaktif", self.toggle_active, Permission.CUSTOMER_ADMIN),
                ("Hapus Pelanggan", self.delete_customer, Permission.CUSTOMER_ADMIN),
            )
        ):
            if self.app.can(permission):
                ttk.Button(actions, text=label, command=command).grid(
                    row=0, column=index, padx=(0, 8)
                )
        pager = ttk.Frame(self)
        pager.grid(row=5, column=0, sticky="ew")
        pager.columnconfigure(0, weight=1)
        self.summary = tk.StringVar(value="Belum memuat data")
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
        if not self._loaded:
            self.load()

    def load(self, *, reset: bool = False, offset: int | None = None) -> None:
        if self.app.tasks.busy:
            return
        query = self.query.get().strip() if reset else self._query
        target_offset = 0 if reset else self.offset if offset is None else max(0, offset)

        def work():
            if query:
                return self.service.search(query, limit=PAGE_SIZE + 1, offset=target_offset)
            return self.service.list(limit=PAGE_SIZE + 1, offset=target_offset)

        def show(rows):
            self._loaded = True
            self.offset = target_offset
            self._query = query
            self._rows = {row.id: row for row in rows[:PAGE_SIZE]}
            self.table.tree.delete(*self.table.tree.get_children())
            for customer in self._rows.values():
                self.table.tree.insert(
                    "",
                    "end",
                    iid=str(customer.id),
                    values=(
                        customer.id,
                        customer.username,
                        customer.email,
                        customer.phone or "—",
                        "Aktif" if customer.is_active else "Nonaktif",
                    ),
                )
            self.previous.state(["!disabled"] if target_offset else ["disabled"])
            self.next.state(["!disabled"] if len(rows) > PAGE_SIZE else ["disabled"])
            if rows:
                self.summary.set(
                    f"Pelanggan {target_offset + 1}–{target_offset + len(self._rows)}"
                    f"  •  Halaman {target_offset // PAGE_SIZE + 1}"
                )
            else:
                self.summary.set("Tidak ada pelanggan pada halaman ini.")

        self.app.tasks.submit(work, show)

    def reset_search(self) -> None:
        if not self.app.tasks.busy:
            self.query.set("")
            self.load(reset=True)

    def selected(self) -> Customer | None:
        if self.app.tasks.busy:
            return None
        selection = self.table.tree.selection()
        if not selection:
            messagebox.showinfo("Pilih pelanggan", "Pilih satu pelanggan pada tabel.", parent=self)
            return None
        return self._rows[int(selection[0])]

    def create_customer(self) -> None:
        if not self.app.tasks.busy:
            CustomerEditor(self)

    def open_selected(self, action: str) -> None:
        customer = self.selected()
        if customer is None:
            return

        def show(detail):
            if action == "edit":
                CustomerEditor(self, detail)
            else:
                CustomerDetails(self, detail)

        self.app.tasks.submit(lambda: self.service.get_detail(customer.id), show)

    def toggle_active(self) -> None:
        customer = self.selected()
        if customer is None:
            return
        action = "Nonaktifkan" if customer.is_active else "Aktifkan"
        if messagebox.askyesno(
            "Ubah status", f"{action} pelanggan {customer.username}?", parent=self
        ):
            self.app.tasks.submit(
                lambda: self.service.set_active(customer.id, not customer.is_active),
                lambda _: self.load(),
            )

    def delete_customer(self) -> None:
        customer = self.selected()
        if customer is None:
            return
        if messagebox.askyesno(
            "Hapus pelanggan",
            f"Hapus pelanggan {customer.username} dan profilnya secara permanen?\n\n"
            "Pelanggan dengan riwayat pemesanan tidak dapat dihapus; gunakan nonaktifkan.",
            parent=self,
        ):
            self.app.tasks.submit(
                lambda: self.service.delete(customer.id), lambda _: self.load(reset=True)
            )


class CustomerEditor(tk.Toplevel):
    def __init__(self, page: CustomersPage, detail: CustomerDetail | None = None) -> None:
        super().__init__(page)
        self.page = page
        self.detail = detail
        self.title("Edit Pelanggan" if detail else "Tambah Pelanggan")
        self.geometry("530x300")
        self.minsize(500, 280)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)
        customer = detail.customer if detail else None
        self.values = {}
        for row, (key, label, value) in enumerate(
            (
                ("username", "Nama / username *", customer.username if customer else ""),
                ("email", "Email *", customer.email if customer else ""),
                ("phone", "Telepon", customer.phone if customer else ""),
            )
        ):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=8, padx=(0, 16))
            variable = tk.StringVar(value=value or "")
            self.values[key] = variable
            entry = ttk.Entry(body, textvariable=variable)
            entry.grid(row=row, column=1, sticky="ew", pady=8)
            if row == 0:
                entry.focus_set()
        ttk.Label(body, text="* Wajib diisi", style="Subtitle.TLabel").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=8
        )
        footer = ttk.Frame(body)
        footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=12)
        ttk.Button(footer, text="Batal", command=self.close).pack(side="left", padx=8)
        ttk.Button(footer, text="Simpan", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        self.bind("<Escape>", lambda _: self.close())

    def save(self) -> None:
        if self.page.app.tasks.busy:
            return
        username, email, phone = (self.values[key].get() for key in ("username", "email", "phone"))
        customer_id = self.detail.customer.id if self.detail else None

        def work():
            service = self.page.service
            if customer_id is None:
                return service.create(username, email, phone)
            return service.update(customer_id, username, email, phone)

        def saved(_):
            self.destroy()
            self.page.load(reset=True)

        self.page.app.tasks.submit(work, saved)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()


class CustomerDetails(tk.Toplevel):
    def __init__(self, page: CustomersPage, detail: CustomerDetail) -> None:
        super().__init__(page)
        self.page = page
        self.detail = detail
        self.offset = 0
        customer = detail.customer
        self.title(f"Pelanggan #{customer.id}")
        self.geometry("720x520")
        self.minsize(640, 400)
        self.transient(page.winfo_toplevel())
        self.grab_set()

        body = ttk.Frame(self, padding=24)
        body.pack(fill="both", expand=True)
        name = (detail.profile.full_name if detail.profile else None) or customer.username
        ttk.Label(body, text=name, style="Title.TLabel").pack(anchor="w")
        if name != customer.username:
            ttk.Label(body, text=f"Username {customer.username}").pack(anchor="w")
        status = "Aktif" if customer.is_active else "Nonaktif"
        ttk.Label(
            body,
            text=f"{customer.email}  •  {customer.phone or 'Telepon —'}  •  {status}",
            wraplength=580,
        ).pack(anchor="w", pady=(4, 16))

        ttk.Label(body, text="Riwayat Pemesanan", style="Subtitle.TLabel").pack(anchor="w")
        self.table = DataTable(
            body,
            [
                ("code", "Kode Booking", 175),
                ("created", "Tanggal", 165),
                ("amount", "Total", 130),
                ("status", "Status", 100),
            ],
        )
        self.table.pack(fill="both", expand=True, pady=(8, 4))
        pager = ttk.Frame(body)
        pager.pack(fill="x")
        self.summary = tk.StringVar()
        ttk.Label(pager, textvariable=self.summary).pack(side="left")
        self.next = ttk.Button(
            pager, text="Berikutnya", command=lambda: self.load(self.offset + PAGE_SIZE)
        )
        self.next.pack(side="right")
        self.previous = ttk.Button(
            pager, text="Sebelumnya", command=lambda: self.load(self.offset - PAGE_SIZE)
        )
        self.previous.pack(side="right", padx=8)
        self.previous.state(["disabled"])
        self.next.state(["disabled"])

        footer = ttk.Frame(body)
        footer.pack(fill="x", pady=(12, 0))
        ttk.Button(footer, text="Tutup", command=self.close).pack(side="right")
        if self.page.app.can(Permission.CUSTOMER_WRITE):
            ttk.Button(footer, text="Edit kontak", command=self.edit).pack(side="right", padx=8)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _: self.close())
        self.load(0)

    def load(self, offset: int) -> None:
        customer_id = self.detail.customer.id

        def work() -> list[Booking]:
            return self.page.bookings.list_by_customer(
                customer_id, limit=PAGE_SIZE + 1, offset=offset
            )

        def show(bookings: list[Booking]) -> None:
            self.offset = offset
            self.table.tree.delete(*self.table.tree.get_children())
            for booking in bookings[:PAGE_SIZE]:
                self.table.tree.insert(
                    "",
                    "end",
                    values=(
                        booking.booking_code,
                        format_wib(booking.created_at),
                        f"Rp {booking.total_amount:,.2f}",
                        booking.status.value,
                    ),
                )
            summary = f"Halaman {offset // PAGE_SIZE + 1}" if bookings else "Belum ada pesanan."
            self.summary.set(summary)
            self.previous.state(["!disabled"] if offset else ["disabled"])
            self.next.state(["!disabled"] if len(bookings) > PAGE_SIZE else ["disabled"])

        self.page.app.tasks.submit(work, show)

    def edit(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()
            CustomerEditor(self.page, self.detail)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()
