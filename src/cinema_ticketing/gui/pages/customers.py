"""GUI Customer/Profile milik Yusep; semua operasi melalui service domain."""

import tkinter as tk
from tkinter import messagebox, ttk

from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.modules.customers.models import Customer, CustomerDetail, ProfileData
from cinema_ticketing.modules.customers.service import CustomerService, ProfileService

PAGE_SIZE = 25


class CustomersPage(ttk.Frame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=28)
        self.app = app
        self.service = CustomerService(app.database)
        self.profiles = ProfileService(app.database)
        self.offset = 0
        self._query = ""
        self._loaded = False
        self._rows: dict[int, Customer] = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        ttk.Label(self, text="Customer & Profile", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            self, text="Kelola pelanggan dan profil dalam satu tempat.", style="Subtitle.TLabel"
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
        ttk.Button(
            toolbar, text="+ Customer", style="Accent.TButton", command=self.create_customer
        ).grid(row=0, column=4, padx=(16, 0))
        ttk.Label(
            toolbar, text="Cari berdasarkan username atau email.", style="Subtitle.TLabel"
        ).grid(row=1, column=0, columnspan=5, sticky="w", pady=(6, 0))
        self.table = DataTable(
            self,
            [
                ("id", "ID", 60),
                ("username", "Username", 160),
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
        for index, (label, command) in enumerate(
            (
                ("Detail & Profil", lambda: self.open_selected("detail")),
                ("Edit", lambda: self.open_selected("edit")),
                ("Aktif / Nonaktif", self.toggle_active),
                ("Hapus Customer", self.delete_customer),
            )
        ):
            ttk.Button(actions, text=label, command=command).grid(row=0, column=index, padx=(0, 8))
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
                    f"Customer {target_offset + 1}–{target_offset + len(self._rows)}"
                    f"  •  Halaman {target_offset // PAGE_SIZE + 1}"
                )
            else:
                self.summary.set("Tidak ada customer pada halaman ini.")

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
            messagebox.showinfo("Pilih customer", "Pilih satu customer pada tabel.", parent=self)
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
            "Ubah status", f"{action} customer {customer.username}?", parent=self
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
            "Hapus customer",
            f"Hapus customer {customer.username} dan profilnya secara permanen?\n\n"
            "Customer dengan riwayat booking tidak dapat dihapus; gunakan nonaktifkan.",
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
        self.title("Edit Customer & Profile" if detail else "Tambah Customer")
        self.geometry("620x650")
        self.minsize(580, 620)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)
        customer = detail.customer if detail else None
        profile = detail.profile if detail else None
        self.values = {}
        for row, (key, label, value) in enumerate(
            (
                ("username", "Username *", customer.username if customer else ""),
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
        self.include_profile = tk.BooleanVar(value=profile is not None)
        ttk.Checkbutton(
            body,
            text="Sertakan perubahan profil",
            variable=self.include_profile,
            command=self.toggle_profile,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(16, 4))
        ttk.Label(
            body,
            text="Jika tidak dicentang, profil yang sudah ada tetap dipertahankan.",
            style="Subtitle.TLabel",
            wraplength=520,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 12))
        self.profile_widgets = []
        for row, (key, label) in enumerate(
            (("full_name", "Nama lengkap"), ("description", "Deskripsi"), ("about", "Tentang")),
            start=5,
        ):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="nw", pady=8)
            field = tk.Text(body, height=2 if key != "about" else 4, width=36, wrap="word")
            field.grid(row=row, column=1, sticky="ew", pady=8)
            field.insert("1.0", (getattr(profile, key) or "") if profile else "")
            self.profile_widgets.append(field)
        ttk.Label(body, text="* Wajib diisi", style="Subtitle.TLabel").grid(
            row=8, column=0, columnspan=2, sticky="w", pady=8
        )
        footer = ttk.Frame(body)
        footer.grid(row=9, column=0, columnspan=2, sticky="e", pady=12)
        ttk.Button(footer, text="Batal", command=self.close).pack(side="left", padx=8)
        ttk.Button(footer, text="Simpan", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        self.bind("<Escape>", lambda _: self.close())
        self.toggle_profile()

    def toggle_profile(self) -> None:
        for field in self.profile_widgets:
            field.configure(state="normal" if self.include_profile.get() else "disabled")

    def save(self) -> None:
        if self.page.app.tasks.busy:
            return
        username, email, phone = (self.values[key].get() for key in ("username", "email", "phone"))
        include_profile = self.include_profile.get()
        profile = ProfileData(
            **{
                key: widget.get("1.0", "end-1c")
                for key, widget in zip(
                    ("full_name", "description", "about"), self.profile_widgets, strict=True
                )
            }
        )
        customer_id = self.detail.customer.id if self.detail else None

        def work():
            service = self.page.service
            if customer_id is None:
                if include_profile:
                    return service.create_with_profile(username, email, phone, profile=profile)
                return service.create(username, email, phone)
            if include_profile:
                return service.update_with_profile(
                    customer_id, username, email, phone, profile=profile
                )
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
        self.title(f"Customer #{detail.customer.id}")
        self.geometry("640x580")
        self.minsize(540, 440)
        self.transient(page.winfo_toplevel())
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.close)
        body = ttk.Frame(self, padding=24)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=detail.customer.username, style="Title.TLabel").pack(anchor="w")
        text = tk.Text(body, wrap="word", padx=12, pady=12, height=16)
        text.pack(fill="both", expand=True, pady=16)
        customer, profile = detail.customer, detail.profile
        lines = [
            f"ID: {customer.id}",
            f"Email: {customer.email}",
            f"Telepon: {customer.phone or '—'}",
            f"Status: {'Aktif' if customer.is_active else 'Nonaktif'}",
            f"Dibuat: {customer.created_at.astimezone().strftime('%d-%m-%Y %H:%M %Z')}",
            "",
            "PROFIL",
        ]
        if profile:
            lines.extend(
                [
                    f"Nama lengkap: {profile.full_name or '—'}",
                    f"Deskripsi: {profile.description or '—'}",
                    f"Tentang: {profile.about or '—'}",
                ]
            )
        else:
            lines.append("Belum ada profil. Gunakan Edit untuk menambahkan profil.")
        text.insert("1.0", "\n".join(lines))
        text.configure(state="disabled")
        scrollbar = ttk.Scrollbar(text, command=text.yview)
        scrollbar.pack(side="right", fill="y")
        text.configure(yscrollcommand=scrollbar.set)
        footer = ttk.Frame(body)
        footer.pack(fill="x")
        if profile:
            ttk.Button(footer, text="Hapus Profil", command=self.delete_profile).pack(side="left")
        ttk.Button(footer, text="Edit Customer & Profil", command=self.edit).pack(side="right")
        ttk.Button(footer, text="Tutup", command=self.close).pack(side="right", padx=8)
        self.bind("<Escape>", lambda _: self.close())

    def edit(self) -> None:
        self.destroy()
        CustomerEditor(self.page, self.detail)

    def delete_profile(self) -> None:
        if self.page.app.tasks.busy:
            return
        if messagebox.askyesno(
            "Hapus profil",
            "Hapus profil ini secara permanen? Data customer tetap tersimpan.",
            parent=self,
        ):

            def deleted(_):
                self.destroy()
                self.page.load()

            self.page.app.tasks.submit(
                lambda: self.page.profiles.delete(self.detail.customer.id), deleted
            )

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()
