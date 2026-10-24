import tkinter as tk
from tkinter import messagebox, ttk

from sqlalchemy.exc import SQLAlchemyError

from cinema_ticketing.core.exceptions import CinemaError
from cinema_ticketing.modules.customers.service import CustomerService


class CustomerView(ttk.Frame):
    """Contoh alur GUI → service → repository: tambah dan daftar pelanggan."""

    def __init__(self, parent, service: CustomerService) -> None:
        super().__init__(parent, padding=24)
        self._service = service
        ttk.Label(self, text="Customer & Profile", font=("TkDefaultFont", 18, "bold")).pack(
            anchor="w"
        )
        ttk.Label(
            self, text="Contoh tambah dan daftar pelanggan. Edit, nonaktifkan, dan profil menyusul."
        ).pack(anchor="w", pady=8)
        form = ttk.Frame(self)
        form.pack(fill="x", pady=8)
        self._fields: dict[str, tk.StringVar] = {}
        for column, label in enumerate(("Nama", "Email", "Telepon")):
            form.columnconfigure(column, weight=1)
            ttk.Label(form, text=label).grid(row=0, column=column, sticky="w")
            variable = tk.StringVar()
            self._fields[label] = variable
            ttk.Entry(form, textvariable=variable).grid(
                row=1, column=column, sticky="ew", padx=(0, 8)
            )
        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=8)
        ttk.Button(actions, text="Tambah", command=self._create).pack(side="left")
        ttk.Button(actions, text="Muat ulang", command=self._refresh).pack(side="left", padx=8)
        self._table = ttk.Treeview(
            self, columns=("id", "name", "email", "phone"), show="headings", height=14
        )
        for column, label in zip(
            ("id", "name", "email", "phone"), ("ID", "Nama", "Email", "Telepon"), strict=True
        ):
            self._table.heading(column, text=label)
            self._table.column(column, width=60 if column == "id" else 200)
        self._table.pack(fill="both", expand=True)
        self._status = tk.StringVar(value="Klik Muat ulang setelah menjalankan migrasi database.")
        ttk.Label(self, textvariable=self._status).pack(anchor="w", pady=8)

    def _refresh(self) -> None:
        try:
            customers = self._service.list()
        except SQLAlchemyError:
            messagebox.showerror(
                "Database", "Tidak dapat membaca pelanggan. Periksa koneksi dan migrasi database."
            )
            return
        for item in self._table.get_children():
            self._table.delete(item)
        for customer in customers:
            self._table.insert(
                "", "end", values=(customer.id, customer.name, customer.email, customer.phone or "")
            )
        self._status.set(f"Menampilkan {len(customers)} pelanggan (maksimal 100).")

    def _create(self) -> None:
        try:
            self._service.create(*(self._fields[key].get() for key in ("Nama", "Email", "Telepon")))
        except CinemaError as exc:
            messagebox.showerror("Validasi", str(exc))
            return
        except SQLAlchemyError:
            messagebox.showerror(
                "Database", "Gagal menyimpan. Periksa koneksi dan migrasi database."
            )
            return
        for variable in self._fields.values():
            variable.set("")
        self._refresh()
