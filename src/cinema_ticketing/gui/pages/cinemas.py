"""GUI Bioskop, Studio, dan Denah Kursi; semua operasi melalui service domain."""

import tkinter as tk
from tkinter import messagebox, ttk

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.gui.components.seat_map import SeatMap
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.modules.cinemas.models import Cinema, Studio
from cinema_ticketing.modules.cinemas.service import CinemaService, SeatService, StudioService

PAGE_SIZE = 25
STUDIO_TYPES = ["REGULAR", "IMAX", "DOLBY", "PREMIERE"]
SEAT_CLASSES = ["REGULAR", "VIP", "SWEETBOX"]


class CinemasPage(ttk.Frame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        self.cinemas = CinemaService(app.database)
        self.studios = StudioService(app.database)
        self.seats = SeatService(app.database)

        self.offset = 0
        self._city_filter = ""
        self._loaded = False
        self._cinema_rows: dict[int, Cinema] = {}
        self._studio_rows: dict[int, Studio] = {}

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Label(header, text="Bioskop & Studio", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Kelola cabang bioskop, studio, dan denah kursi studio.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        toolbar = ttk.Frame(self)
        toolbar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        toolbar.columnconfigure(1, weight=1)

        ttk.Label(toolbar, text="Kota:").grid(row=0, column=0, padx=(0, 8))
        self.city_var = tk.StringVar()
        city_entry = ttk.Entry(toolbar, textvariable=self.city_var, width=24)
        city_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        city_entry.bind("<Return>", lambda _: self.load_cinemas(reset=True))

        self.active_only_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            toolbar,
            text="Hanya aktif",
            variable=self.active_only_var,
            command=lambda: self.load_cinemas(reset=True),
        ).grid(row=0, column=2, padx=(0, 8))

        ttk.Button(toolbar, text="Cari", command=lambda: self.load_cinemas(reset=True)).grid(
            row=0, column=3
        )
        ttk.Button(toolbar, text="Reset", command=self.reset_filter).grid(row=0, column=4, padx=8)
        ttk.Button(toolbar, text="Muat ulang", command=self.load_cinemas).grid(row=0, column=5)
        ttk.Button(
            toolbar, text="+ Bioskop", style="Accent.TButton", command=self.create_cinema
        ).grid(row=0, column=6, padx=(12, 0))

        # Panel kiri: Daftar Bioskop + Studio
        left = ttk.Frame(self)
        left.grid(row=2, column=0, sticky="nsew", padx=(0, 12))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)
        left.rowconfigure(5, weight=1)

        ttk.Label(left, text="Daftar Bioskop", font=("DejaVu Sans", 11, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        self.cinema_table = DataTable(
            left,
            [
                ("id", "ID", 50),
                ("name", "Nama Bioskop", 180),
                ("city", "Kota", 110),
                ("address", "Alamat", 200),
                ("status", "Status", 80),
            ],
        )
        self.cinema_table.grid(row=1, column=0, sticky="nsew")
        self.cinema_table.tree.bind("<<TreeviewSelect>>", lambda _: self.on_cinema_selected())
        self.cinema_table.tree.bind("<Double-1>", lambda _: self.edit_cinema())

        cinema_actions = ttk.Frame(left)
        cinema_actions.grid(row=2, column=0, sticky="ew", pady=(8, 4))
        ttk.Button(cinema_actions, text="Edit Bioskop", command=self.edit_cinema).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(cinema_actions, text="Nonaktifkan Bioskop", command=self.deactivate_cinema).pack(
            side="left"
        )

        pager = ttk.Frame(left)
        pager.grid(row=3, column=0, sticky="ew", pady=(0, 14))
        pager.columnconfigure(0, weight=1)
        self.summary = tk.StringVar(value="Belum memuat data")
        ttk.Label(pager, textvariable=self.summary, style="Subtitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.previous = ttk.Button(
            pager,
            text="Sebelumnya",
            command=lambda: self.load_cinemas(offset=self.offset - PAGE_SIZE),
        )
        self.previous.grid(row=0, column=1, padx=8)
        self.next = ttk.Button(
            pager,
            text="Berikutnya",
            command=lambda: self.load_cinemas(offset=self.offset + PAGE_SIZE),
        )
        self.next.grid(row=0, column=2)
        self.previous.state(["disabled"])
        self.next.state(["disabled"])

        ttk.Label(left, text="Studio pada Bioskop Terpilih", font=("DejaVu Sans", 11, "bold")).grid(
            row=4, column=0, sticky="w", pady=(4, 6)
        )
        self.studio_table = DataTable(
            left,
            [
                ("id", "ID", 50),
                ("name", "Nama Studio", 170),
                ("type", "Tipe", 100),
                ("status", "Status", 80),
            ],
        )
        self.studio_table.grid(row=5, column=0, sticky="nsew")
        self.studio_table.tree.bind("<<TreeviewSelect>>", lambda _: self.on_studio_selected())
        self.studio_table.tree.bind("<Double-1>", lambda _: self.edit_studio())

        studio_actions = ttk.Frame(left)
        studio_actions.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(
            studio_actions, text="+ Studio", style="Accent.TButton", command=self.create_studio
        ).pack(side="left", padx=(0, 8))
        ttk.Button(studio_actions, text="Edit Studio", command=self.edit_studio).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(studio_actions, text="Nonaktifkan Studio", command=self.deactivate_studio).pack(
            side="left"
        )

        # Panel kanan: Denah Kursi Studio
        right = ttk.Frame(self)
        right.grid(row=2, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        ttk.Label(right, text="Denah Kursi Studio", font=("DejaVu Sans", 11, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        self.seat_selection_var = tk.StringVar(value="Klik kursi aktif pada denah untuk memilih.")
        self.seat_map = SeatMap(right, selectable=True, on_selection_change=self._on_seats_changed)
        self.seat_map.grid(row=1, column=0, sticky="nsew")

        ttk.Label(right, textvariable=self.seat_selection_var, style="Subtitle.TLabel").grid(
            row=2, column=0, sticky="w", pady=(6, 0)
        )

        seat_actions = ttk.Frame(right)
        seat_actions.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(
            seat_actions,
            text="Generate Denah",
            style="Accent.TButton",
            command=self.generate_layout,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(seat_actions, text="+ Kursi Satuan", command=self.create_seat).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(seat_actions, text="Nonaktifkan Kursi", command=self.deactivate_seat).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(seat_actions, text="Muat Denah", command=self.on_studio_selected).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(seat_actions, text="Reset pilihan", command=self.seat_map.clear_selection).pack(
            side="left"
        )

    def on_show(self) -> None:
        if not self._loaded:
            self.load_cinemas()

    def _on_seats_changed(self, seat_ids: list[int]) -> None:
        if not seat_ids:
            self.seat_selection_var.set("Klik kursi aktif pada denah untuk memilih.")
            return
        labels = ", ".join(self.seat_map.selected_labels())
        self.seat_selection_var.set(f"Kursi dipilih: {labels} ({len(seat_ids)} kursi)")

    def load_cinemas(self, *, reset: bool = False, offset: int | None = None) -> None:
        if self.app.tasks.busy:
            return
        city = self.city_var.get().strip() if reset else self._city_filter
        active_only = self.active_only_var.get()
        target_offset = 0 if reset else self.offset if offset is None else max(0, offset)

        def work():
            return self.cinemas.list_filtered(
                city or None, active_only=active_only, limit=PAGE_SIZE + 1, offset=target_offset
            )

        def show(rows):
            self._loaded = True
            self.offset = target_offset
            self._city_filter = city
            self._cinema_rows = {row.id: row for row in rows[:PAGE_SIZE]}
            self.cinema_table.tree.delete(*self.cinema_table.tree.get_children())
            for cinema in self._cinema_rows.values():
                self.cinema_table.tree.insert(
                    "",
                    "end",
                    iid=str(cinema.id),
                    values=(
                        cinema.id,
                        cinema.name,
                        cinema.city or "—",
                        cinema.address,
                        "Aktif" if cinema.is_active else "Nonaktif",
                    ),
                )
            self.previous.state(["!disabled"] if target_offset else ["disabled"])
            self.next.state(["!disabled"] if len(rows) > PAGE_SIZE else ["disabled"])
            if rows:
                self.summary.set(
                    f"Bioskop {target_offset + 1}–{target_offset + len(self._cinema_rows)}"
                    f"  •  Halaman {target_offset // PAGE_SIZE + 1}"
                )
            else:
                self.summary.set("Tidak ada bioskop pada halaman ini.")
            self._clear_studios()

        self.app.tasks.submit(work, show)

    def reset_filter(self) -> None:
        if not self.app.tasks.busy:
            self.city_var.set("")
            self.active_only_var.set(True)
            self.load_cinemas(reset=True)

    def _clear_studios(self) -> None:
        self._studio_rows.clear()
        self.studio_table.tree.delete(*self.studio_table.tree.get_children())
        self.seat_map.clear("Pilih studio untuk melihat denah kursi.")

    def selected_cinema(self) -> Cinema | None:
        selection = self.cinema_table.tree.selection()
        if not selection:
            return None
        return self._cinema_rows.get(int(selection[0]))

    def selected_studio(self) -> Studio | None:
        selection = self.studio_table.tree.selection()
        if not selection:
            return None
        return self._studio_rows.get(int(selection[0]))

    def on_cinema_selected(self) -> None:
        cinema = self.selected_cinema()
        if cinema is None or self.app.tasks.busy:
            return
        active_only = self.active_only_var.get()

        def work():
            return self.studios.list_by_cinema(cinema.id, active_only=active_only)

        def show(studios):
            self._studio_rows = {row.id: row for row in studios}
            self.studio_table.tree.delete(*self.studio_table.tree.get_children())
            for studio in studios:
                self.studio_table.tree.insert(
                    "",
                    "end",
                    iid=str(studio.id),
                    values=(
                        studio.id,
                        studio.studio_name,
                        studio.studio_type,
                        "Aktif" if studio.is_active else "Nonaktif",
                    ),
                )
            self.seat_map.clear("Pilih studio untuk melihat denah kursi.")

        self.app.tasks.submit(work, show)

    def on_studio_selected(self) -> None:
        studio = self.selected_studio()
        if studio is None or self.app.tasks.busy:
            return
        if not studio.is_active:
            self.seat_map.clear("Studio nonaktif; denah kursi tidak ditampilkan.")
            return

        def work():
            return self.seats.get_layout(studio.id)

        self.app.tasks.submit(work, self.seat_map.set_layout)

    def create_cinema(self) -> None:
        if not self.app.tasks.busy:
            CinemaEditor(self)

    def edit_cinema(self) -> None:
        cinema = self.selected_cinema()
        if cinema is None:
            messagebox.showinfo(
                "Pilih bioskop", "Pilih bioskop dari tabel terlebih dahulu.", parent=self
            )
            return
        if not self.app.tasks.busy:
            CinemaEditor(self, cinema)

    def deactivate_cinema(self) -> None:
        cinema = self.selected_cinema()
        if cinema is None:
            messagebox.showinfo(
                "Pilih bioskop", "Pilih bioskop dari tabel terlebih dahulu.", parent=self
            )
            return
        if not cinema.is_active:
            messagebox.showinfo("Sudah nonaktif", "Bioskop ini sudah nonaktif.", parent=self)
            return
        if not messagebox.askyesno(
            "Konfirmasi nonaktifkan bioskop",
            f"Nonaktifkan bioskop '{cinema.name}'?\n"
            "Seluruh studio dan kursi di dalamnya juga akan dinonaktifkan.",
            parent=self,
        ):
            return
        self.app.tasks.submit(
            lambda: self.cinemas.deactivate(cinema.id),
            lambda _: self.load_cinemas(),
        )

    def create_studio(self) -> None:
        cinema = self.selected_cinema()
        if cinema is None:
            messagebox.showinfo("Pilih bioskop", "Pilih bioskop terlebih dahulu.", parent=self)
            return
        if not self.app.tasks.busy:
            StudioEditor(self, cinema)

    def edit_studio(self) -> None:
        cinema = self.selected_cinema()
        studio = self.selected_studio()
        if cinema is None or studio is None:
            messagebox.showinfo(
                "Pilih studio", "Pilih studio dari tabel terlebih dahulu.", parent=self
            )
            return
        if not self.app.tasks.busy:
            StudioEditor(self, cinema, studio)

    def deactivate_studio(self) -> None:
        studio = self.selected_studio()
        if studio is None:
            messagebox.showinfo(
                "Pilih studio", "Pilih studio dari tabel terlebih dahulu.", parent=self
            )
            return
        if not studio.is_active:
            messagebox.showinfo("Sudah nonaktif", "Studio ini sudah nonaktif.", parent=self)
            return
        if not messagebox.askyesno(
            "Konfirmasi nonaktifkan studio",
            f"Nonaktifkan studio '{studio.studio_name}'?\n"
            "Seluruh kursi di dalamnya juga akan dinonaktifkan.",
            parent=self,
        ):
            return
        self.app.tasks.submit(
            lambda: self.studios.deactivate(studio.id),
            lambda _: self.on_cinema_selected(),
        )

    def generate_layout(self) -> None:
        studio = self.selected_studio()
        if studio is None:
            messagebox.showinfo("Pilih studio", "Pilih studio terlebih dahulu.", parent=self)
            return
        if not self.app.tasks.busy:
            GenerateLayoutDialog(self, studio)

    def create_seat(self) -> None:
        studio = self.selected_studio()
        if studio is None:
            messagebox.showinfo("Pilih studio", "Pilih studio terlebih dahulu.", parent=self)
            return
        if not self.app.tasks.busy:
            SeatEditor(self, studio)

    def deactivate_seat(self) -> None:
        if self.app.tasks.busy:
            return
        selected = self.seat_map.selected_seats()
        if len(selected) != 1:
            messagebox.showinfo("Pilih kursi", "Pilih satu kursi pada denah.", parent=self)
            return
        seat = selected[0]
        if messagebox.askyesno(
            "Nonaktifkan kursi",
            f"Nonaktifkan kursi {seat.seat_row}{seat.seat_number}?",
            parent=self,
        ):
            self.app.tasks.submit(
                lambda: self.seats.deactivate_seat(seat.id), lambda _: self.on_studio_selected()
            )


class CinemaEditor(tk.Toplevel):
    def __init__(self, page: CinemasPage, cinema: Cinema | None = None) -> None:
        super().__init__(page)
        self.page = page
        self.cinema = cinema
        self.title("Edit Bioskop" if cinema else "Tambah Bioskop")
        self.geometry("500x320")
        self.minsize(460, 300)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)

        self.name_var = tk.StringVar(value=cinema.name if cinema else "")
        self.city_var = tk.StringVar(value=(cinema.city or "") if cinema else "")
        self.address_var = tk.StringVar(value=cinema.address if cinema else "")

        fields = (
            ("Nama bioskop *", self.name_var),
            ("Kota", self.city_var),
            ("Alamat *", self.address_var),
        )
        for row, (label, var) in enumerate(fields):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=8, padx=(0, 16))
            entry = ttk.Entry(body, textvariable=var)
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
        name = self.name_var.get()
        address = self.address_var.get()
        city = self.city_var.get()

        def work():
            if self.cinema is None:
                return self.page.cinemas.create(name, address, city or None)
            return self.page.cinemas.update(
                self.cinema.id, name=name, address=address, city=city or None
            )

        def saved(_):
            self.close()
            self.page.load_cinemas()

        self.page.app.tasks.submit(work, saved)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()


class StudioEditor(tk.Toplevel):
    def __init__(self, page: CinemasPage, cinema: Cinema, studio: Studio | None = None) -> None:
        super().__init__(page)
        self.page = page
        self.cinema = cinema
        self.studio = studio
        self.title("Edit Studio" if studio else "Tambah Studio")
        self.geometry("460x280")
        self.minsize(420, 260)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)

        ttk.Label(body, text="Bioskop").grid(row=0, column=0, sticky="w", pady=8, padx=(0, 16))
        ttk.Label(body, text=cinema.name).grid(row=0, column=1, sticky="w", pady=8)

        self.name_var = tk.StringVar(value=studio.studio_name if studio else "")
        self.type_var = tk.StringVar(value=studio.studio_type if studio else "REGULAR")

        ttk.Label(body, text="Nama studio *").grid(
            row=1, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        name_entry = ttk.Entry(body, textvariable=self.name_var)
        name_entry.grid(row=1, column=1, sticky="ew", pady=8)
        name_entry.focus_set()

        ttk.Label(body, text="Tipe studio *").grid(
            row=2, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Combobox(body, textvariable=self.type_var, values=STUDIO_TYPES, state="readonly").grid(
            row=2, column=1, sticky="ew", pady=8
        )

        footer = ttk.Frame(body)
        footer.grid(row=3, column=0, columnspan=2, sticky="e", pady=16)
        ttk.Button(footer, text="Batal", command=self.close).pack(side="left", padx=8)
        ttk.Button(footer, text="Simpan", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        self.bind("<Escape>", lambda _: self.close())

    def save(self) -> None:
        if self.page.app.tasks.busy:
            return
        studio_name = self.name_var.get()
        studio_type = self.type_var.get()

        def work():
            if self.studio is None:
                return self.page.studios.create(self.cinema.id, studio_name, studio_type)
            return self.page.studios.update(
                self.studio.id, studio_name=studio_name, studio_type=studio_type
            )

        def saved(_):
            self.close()
            self.page.on_cinema_selected()

        self.page.app.tasks.submit(work, saved)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()


class GenerateLayoutDialog(tk.Toplevel):
    def __init__(self, page: CinemasPage, studio: Studio) -> None:
        super().__init__(page)
        self.page = page
        self.studio = studio
        self.title(f"Generate Denah — {studio.studio_name}")
        self.geometry("460x300")
        self.minsize(420, 280)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)

        self.rows_var = tk.StringVar(value="A-D")
        self.seats_per_row_var = tk.StringVar(value="8")
        self.seat_class_var = tk.StringVar(value="REGULAR")

        ttk.Label(body, text="Baris (mis. A-D atau A,B,C) *").grid(
            row=0, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        rows_entry = ttk.Entry(body, textvariable=self.rows_var)
        rows_entry.grid(row=0, column=1, sticky="ew", pady=8)
        rows_entry.focus_set()

        ttk.Label(body, text="Kursi per baris *").grid(
            row=1, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Entry(body, textvariable=self.seats_per_row_var).grid(
            row=1, column=1, sticky="ew", pady=8
        )

        ttk.Label(body, text="Kelas kursi *").grid(
            row=2, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Combobox(
            body, textvariable=self.seat_class_var, values=SEAT_CLASSES, state="readonly"
        ).grid(row=2, column=1, sticky="ew", pady=8)

        footer = ttk.Frame(body)
        footer.grid(row=3, column=0, columnspan=2, sticky="e", pady=16)
        ttk.Button(footer, text="Batal", command=self.close).pack(side="left", padx=8)
        ttk.Button(footer, text="Generate", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        self.bind("<Escape>", lambda _: self.close())

    def save(self) -> None:
        if self.page.app.tasks.busy:
            return
        rows = self.rows_var.get()
        seat_class = self.seat_class_var.get()
        try:
            seats_per_row = int(self.seats_per_row_var.get().strip())
        except ValueError:
            self.page.app.show_error(ValidationError("Kursi per baris harus berupa angka bulat."))
            return

        def work():
            return self.page.seats.generate_layout(self.studio.id, rows, seats_per_row, seat_class)

        def saved(_):
            self.close()
            self.page.on_studio_selected()

        self.page.app.tasks.submit(work, saved)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()


class SeatEditor(tk.Toplevel):
    def __init__(self, page: CinemasPage, studio: Studio) -> None:
        super().__init__(page)
        self.page = page
        self.studio = studio
        self.title(f"Tambah Kursi — {studio.studio_name}")
        self.geometry("440x280")
        self.minsize(400, 260)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)

        self.row_var = tk.StringVar()
        self.number_var = tk.StringVar()
        self.class_var = tk.StringVar(value="REGULAR")

        ttk.Label(body, text="Baris (mis. A) *").grid(
            row=0, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        row_entry = ttk.Entry(body, textvariable=self.row_var)
        row_entry.grid(row=0, column=1, sticky="ew", pady=8)
        row_entry.focus_set()

        ttk.Label(body, text="Nomor kursi *").grid(
            row=1, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Entry(body, textvariable=self.number_var).grid(row=1, column=1, sticky="ew", pady=8)

        ttk.Label(body, text="Kelas kursi *").grid(
            row=2, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Combobox(body, textvariable=self.class_var, values=SEAT_CLASSES, state="readonly").grid(
            row=2, column=1, sticky="ew", pady=8
        )

        footer = ttk.Frame(body)
        footer.grid(row=3, column=0, columnspan=2, sticky="e", pady=16)
        ttk.Button(footer, text="Batal", command=self.close).pack(side="left", padx=8)
        ttk.Button(footer, text="Simpan", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        self.bind("<Escape>", lambda _: self.close())

    def save(self) -> None:
        if self.page.app.tasks.busy:
            return
        seat_row = self.row_var.get()
        seat_class = self.class_var.get()
        try:
            seat_number = int(self.number_var.get().strip())
        except ValueError:
            self.page.app.show_error(ValidationError("Nomor kursi harus berupa angka bulat."))
            return

        def work():
            return self.page.seats.create_seat(self.studio.id, seat_row, seat_number, seat_class)

        def saved(_):
            self.close()
            self.page.on_studio_selected()

        self.page.app.tasks.submit(work, saved)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()
