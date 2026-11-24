"""GUI Jadwal Tayang dan Ketersediaan Kursi; semua operasi melalui service domain."""

import tkinter as tk
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from tkinter import messagebox, ttk

from cinema_ticketing.core.enums import ShowtimeStatus
from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.gui import WIB
from cinema_ticketing.gui.catalog import list_catalog
from cinema_ticketing.gui.components.seat_map import SeatMap
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.modules.cinemas.models import Cinema, Studio
from cinema_ticketing.modules.cinemas.service import CinemaService, StudioService
from cinema_ticketing.modules.movies.models import Movie, Showtime, ShowtimeSeatAvailability
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService

PAGE_SIZE = 25


def parse_showtime_start(date_text: str, time_text: str) -> datetime:
    """Parse tanggal (YYYY-MM-DD) dan jam (HH:MM) WIB menjadi aware datetime."""
    try:
        parsed = datetime.strptime(f"{date_text.strip()} {time_text.strip()}", "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise ValidationError(
            "Format waktu mulai harus YYYY-MM-DD dan HH:MM (mis. 2026-12-01 dan 14:30)."
        ) from exc
    return parsed.replace(tzinfo=WIB)


class ShowtimesPage(ttk.Frame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=20)
        self.app = app
        self.service = ShowtimeService(app.database)
        self.movies = MovieService(app.database)
        self.cinemas = CinemaService(app.database)
        self.studios = StudioService(app.database)

        self.offset = 0
        self._loaded = False
        self._rows: dict[int, Showtime] = {}
        self._movie_options: dict[str, int] = {}
        self._studio_options: dict[str, int] = {}
        self._movie_names: dict[int, str] = {}
        self._studio_names: dict[int, str] = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        toolbar = ttk.Frame(self)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        toolbar.columnconfigure(2, weight=1)
        toolbar.columnconfigure(4, weight=1)

        self.upcoming_only_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            toolbar,
            text="Jadwal mendatang",
            variable=self.upcoming_only_var,
            command=lambda: self.load(reset=True),
        ).grid(row=0, column=0, padx=(0, 12))

        ttk.Label(toolbar, text="Film:").grid(row=0, column=1, padx=(0, 6))
        self.movie_filter_var = tk.StringVar(value="Semua film")
        self.movie_combo = ttk.Combobox(
            toolbar, textvariable=self.movie_filter_var, values=["Semua film"], state="readonly"
        )
        self.movie_combo.grid(row=0, column=2, sticky="ew", padx=(0, 12))

        ttk.Label(toolbar, text="Studio:").grid(row=0, column=3, padx=(0, 6))
        self.studio_filter_var = tk.StringVar(value="Semua studio")
        self.studio_combo = ttk.Combobox(
            toolbar, textvariable=self.studio_filter_var, values=["Semua studio"], state="readonly"
        )
        self.studio_combo.grid(row=0, column=4, sticky="ew", padx=(0, 12))

        ttk.Button(toolbar, text="Tampilkan", command=lambda: self.load(reset=True)).grid(
            row=0, column=5
        )
        ttk.Button(toolbar, text="Reset", command=self.reset_filter).grid(row=0, column=6, padx=8)
        ttk.Button(
            toolbar, text="+ Jadwal", style="Accent.TButton", command=self.create_showtime
        ).grid(row=0, column=7, padx=(8, 0))

        ttk.Label(
            self,
            text=(
                "Waktu tayang ditampilkan dalam WIB (UTC+7). "
                "Filter film/studio berlaku pada mode Jadwal mendatang."
            ),
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(0, 10))

        self.table = DataTable(
            self,
            [
                ("id", "ID", 60),
                ("movie", "Film", 220),
                ("studio", "Bioskop / Studio", 220),
                ("starts", "Mulai (WIB)", 150),
                ("ends", "Selesai (WIB)", 150),
                ("price", "Harga Dasar (Rp)", 130),
                ("status", "Status", 110),
            ],
        )
        self.table.grid(row=2, column=0, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _: self.view_availability())

        actions = ttk.Frame(self)
        actions.grid(row=3, column=0, sticky="ew", pady=12)
        ttk.Button(
            actions,
            text="Ketersediaan Kursi",
            style="Accent.TButton",
            command=self.view_availability,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Batalkan Jadwal", command=self.cancel_showtime).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(actions, text="Selesaikan Jadwal", command=self.complete_showtime).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(actions, text="Muat ulang", command=self.load).pack(side="left")

        pager = ttk.Frame(self)
        pager.grid(row=4, column=0, sticky="ew")
        pager.columnconfigure(0, weight=1)
        self.summary = tk.StringVar(value="Belum memuat data")
        ttk.Label(pager, textvariable=self.summary, style="Subtitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.previous = ttk.Button(
            pager,
            text="Sebelumnya",
            command=lambda: self.load(offset=self.offset - PAGE_SIZE),
        )
        self.previous.grid(row=0, column=1, padx=8)
        self.next = ttk.Button(
            pager,
            text="Berikutnya",
            command=lambda: self.load(offset=self.offset + PAGE_SIZE),
        )
        self.next.grid(row=0, column=2)
        self.previous.state(["disabled"])
        self.next.state(["disabled"])

    def on_show(self) -> None:
        self.load(reset=not self._loaded, refresh_options=True)

    def _selected_filters(self) -> tuple[bool, int | None, int | None]:
        upcoming_only = self.upcoming_only_var.get()
        movie_id = self._movie_options.get(self.movie_filter_var.get())
        studio_id = self._studio_options.get(self.studio_filter_var.get())
        return upcoming_only, movie_id, studio_id

    def _set_options(
        self, movies: list[Movie], cinemas: list[Cinema], studios: list[Studio]
    ) -> None:
        _, selected_movie, selected_studio = self._selected_filters()
        cinema_names = {cinema.id: cinema.name for cinema in cinemas}
        self._movie_names = {movie.id: movie.title for movie in movies}
        self._studio_names = {
            studio.id: (
                f"{cinema_names.get(studio.cinema_id, f'Bioskop #{studio.cinema_id}')} "
                f"— {studio.studio_name}"
            )
            for studio in studios
        }
        self._movie_options = {f"{name} (#{key})": key for key, name in self._movie_names.items()}
        self._studio_options = {f"{name} (#{key})": key for key, name in self._studio_names.items()}
        for combo, variable, options, selected, fallback in (
            (
                self.movie_combo,
                self.movie_filter_var,
                self._movie_options,
                selected_movie,
                "Semua film",
            ),
            (
                self.studio_combo,
                self.studio_filter_var,
                self._studio_options,
                selected_studio,
                "Semua studio",
            ),
        ):
            combo.configure(values=[fallback, *options])
            variable.set(
                next((label for label, key in options.items() if key == selected), fallback)
            )

    def load(
        self, *, reset: bool = False, offset: int | None = None, refresh_options: bool = False
    ) -> None:
        if self.app.tasks.busy:
            return
        upcoming_only, movie_id, studio_id = self._selected_filters()
        target_offset = 0 if reset else self.offset if offset is None else max(0, offset)
        fetch_options = refresh_options or not self._loaded

        def work():
            options = None
            if fetch_options:
                options = (
                    list_catalog(self.movies.list),
                    list_catalog(self.cinemas.list),
                    list_catalog(self.studios.list),
                )
            rows = self.service.list_filtered(
                upcoming_only=upcoming_only,
                movie_id=movie_id,
                studio_id=studio_id,
                limit=PAGE_SIZE + 1,
                offset=target_offset,
            )
            return rows, options

        def show(result):
            rows, options = result
            self._loaded = True
            self.offset = target_offset
            if options is not None:
                self._set_options(*options)
            self._rows = {row.id: row for row in rows[:PAGE_SIZE]}
            self.table.tree.delete(*self.table.tree.get_children())
            for st in self._rows.values():
                self.table.tree.insert(
                    "",
                    "end",
                    iid=str(st.id),
                    values=(
                        st.id,
                        self._movie_names.get(st.movie_id, f"Film #{st.movie_id}"),
                        self._studio_names.get(st.studio_id, f"Studio #{st.studio_id}"),
                        st.starts_at.astimezone(WIB).strftime("%d-%m-%Y %H:%M"),
                        st.ends_at.astimezone(WIB).strftime("%d-%m-%Y %H:%M"),
                        f"{st.base_price:,.0f}",
                        st.status.value,
                    ),
                )
            self.previous.state(["!disabled"] if target_offset else ["disabled"])
            self.next.state(["!disabled"] if len(rows) > PAGE_SIZE else ["disabled"])
            if rows:
                self.summary.set(
                    f"Jadwal {target_offset + 1}–{target_offset + len(self._rows)}"
                    f"  •  Halaman {target_offset // PAGE_SIZE + 1}"
                )
            else:
                self.summary.set("Tidak ada jadwal tayang pada halaman ini.")

        self.app.tasks.submit(work, show)

    def reset_filter(self) -> None:
        if not self.app.tasks.busy:
            self.upcoming_only_var.set(True)
            self.movie_filter_var.set("Semua film")
            self.studio_filter_var.set("Semua studio")
            self.load(reset=True, refresh_options=True)

    def selected_showtime(self) -> Showtime | None:
        selection = self.table.tree.selection()
        if not selection:
            return None
        return self._rows.get(int(selection[0]))

    def create_showtime(self) -> None:
        if not self.app.tasks.busy:
            ShowtimeEditor(self)

    def view_availability(self) -> None:
        showtime = self.selected_showtime()
        if showtime is None:
            messagebox.showinfo(
                "Pilih jadwal", "Pilih jadwal tayang dari tabel terlebih dahulu.", parent=self
            )
            return
        if self.app.tasks.busy:
            return

        def work():
            return self.service.get_seat_availability(showtime.id)

        def show(availability: ShowtimeSeatAvailability):
            movie_title = self._movie_names.get(showtime.movie_id, f"Film #{showtime.movie_id}")
            studio_label = self._studio_names.get(
                showtime.studio_id, f"Studio #{showtime.studio_id}"
            )
            ShowtimeAvailabilityDialog(self, movie_title, studio_label, availability)

        self.app.tasks.submit(work, show)

    def cancel_showtime(self) -> None:
        showtime = self.selected_showtime()
        if showtime is None:
            messagebox.showinfo(
                "Pilih jadwal", "Pilih jadwal tayang dari tabel terlebih dahulu.", parent=self
            )
            return
        if showtime.status != ShowtimeStatus.SCHEDULED:
            messagebox.showinfo(
                "Tidak dapat dibatalkan",
                f"Jadwal sudah berstatus {showtime.status.value}.",
                parent=self,
            )
            return
        if not messagebox.askyesno(
            "Konfirmasi batalkan jadwal",
            f"Batalkan jadwal #{showtime.id}?\n"
            "Booking terkait akan dibatalkan sesuai aturan domain.",
            parent=self,
        ):
            return
        self.app.tasks.submit(
            lambda: self.service.cancel(showtime.id),
            lambda _: self.load(),
        )

    def complete_showtime(self) -> None:
        showtime = self.selected_showtime()
        if showtime is None:
            messagebox.showinfo(
                "Pilih jadwal", "Pilih jadwal tayang dari tabel terlebih dahulu.", parent=self
            )
            return
        if showtime.status != ShowtimeStatus.SCHEDULED:
            messagebox.showinfo(
                "Tidak dapat diselesaikan",
                f"Jadwal sudah berstatus {showtime.status.value}.",
                parent=self,
            )
            return
        if not messagebox.askyesno(
            "Konfirmasi selesaikan jadwal",
            f"Tandai jadwal #{showtime.id} sebagai COMPLETED?",
            parent=self,
        ):
            return
        self.app.tasks.submit(
            lambda: self.service.complete(showtime.id),
            lambda _: self.load(),
        )


class ShowtimeEditor(tk.Toplevel):
    def __init__(self, page: ShowtimesPage) -> None:
        super().__init__(page)
        self.page = page
        self.title("Tambah Jadwal Tayang")
        self.geometry("540x360")
        self.minsize(500, 340)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)

        movie_choices = list(page._movie_options.keys())
        studio_choices = list(page._studio_options.keys())
        default_date = (datetime.now(WIB) + timedelta(days=1)).date().isoformat()

        self.movie_var = tk.StringVar(value=movie_choices[0] if movie_choices else "")
        self.studio_var = tk.StringVar(value=studio_choices[0] if studio_choices else "")
        self.date_var = tk.StringVar(value=default_date)
        self.time_var = tk.StringVar(value="14:00")
        self.price_var = tk.StringVar(value="50000")

        ttk.Label(body, text="Film *").grid(row=0, column=0, sticky="w", pady=8, padx=(0, 16))
        ttk.Combobox(
            body, textvariable=self.movie_var, values=movie_choices, state="readonly"
        ).grid(row=0, column=1, sticky="ew", pady=8)

        ttk.Label(body, text="Studio *").grid(row=1, column=0, sticky="w", pady=8, padx=(0, 16))
        ttk.Combobox(
            body, textvariable=self.studio_var, values=studio_choices, state="readonly"
        ).grid(row=1, column=1, sticky="ew", pady=8)

        ttk.Label(body, text="Tanggal (YYYY-MM-DD) *").grid(
            row=2, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Entry(body, textvariable=self.date_var).grid(row=2, column=1, sticky="ew", pady=8)

        ttk.Label(body, text="Jam mulai WIB (HH:MM) *").grid(
            row=3, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Entry(body, textvariable=self.time_var).grid(row=3, column=1, sticky="ew", pady=8)

        ttk.Label(body, text="Harga dasar (Rp) *").grid(
            row=4, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Entry(body, textvariable=self.price_var).grid(row=4, column=1, sticky="ew", pady=8)

        ttk.Label(
            body,
            text="Waktu selesai dihitung otomatis dari durasi film.",
            style="Subtitle.TLabel",
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=6)

        footer = ttk.Frame(body)
        footer.grid(row=6, column=0, columnspan=2, sticky="e", pady=12)
        ttk.Button(footer, text="Batal", command=self.close).pack(side="left", padx=8)
        ttk.Button(footer, text="Simpan", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        self.bind("<Escape>", lambda _: self.close())

    def save(self) -> None:
        if self.page.app.tasks.busy:
            return
        movie_id = self.page._movie_options.get(self.movie_var.get())
        studio_id = self.page._studio_options.get(self.studio_var.get())
        if movie_id is None or studio_id is None:
            self.page.app.show_error(
                ValidationError("Pastikan terdapat minimal satu film dan studio aktif.")
            )
            return
        try:
            starts_at = parse_showtime_start(self.date_var.get(), self.time_var.get())
            base_price = Decimal(self.price_var.get().strip())
        except ValidationError as exc:
            self.page.app.show_error(exc)
            return
        except InvalidOperation:
            self.page.app.show_error(ValidationError("Harga dasar harus berupa angka yang valid."))
            return

        def work():
            return self.page.service.create(
                movie_id=movie_id,
                studio_id=studio_id,
                starts_at=starts_at,
                base_price=base_price,
            )

        def saved(_):
            self.close()
            self.page.load()

        self.page.app.tasks.submit(work, saved)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()


class ShowtimeAvailabilityDialog(tk.Toplevel):
    def __init__(
        self,
        page: ShowtimesPage,
        movie_title: str,
        studio_label: str,
        availability: ShowtimeSeatAvailability,
    ) -> None:
        super().__init__(page)
        self.title(f"Ketersediaan Kursi — Jadwal #{availability.showtime.id}")
        self.geometry("760x540")
        self.minsize(680, 460)
        self.transient(page.winfo_toplevel())
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self, padding=(24, 20, 24, 8))
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text=movie_title, font=("DejaVu Sans", 14, "bold")).pack(anchor="w")
        starts_wib = availability.showtime.starts_at.astimezone(WIB).strftime("%d-%m-%Y %H:%M")
        ttk.Label(
            header,
            text=(
                f"{studio_label}  •  "
                f"{starts_wib} WIB  •  "
                f"Status: {availability.showtime.status.value}"
            ),
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        body = ttk.Frame(self, padding=(24, 8, 24, 20))
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        self._base_price = availability.showtime.base_price
        self.selection_var = tk.StringVar(value="Klik kursi yang tersedia untuk memilih.")
        self.seat_map = SeatMap(body, selectable=True, on_selection_change=self._on_seats_changed)
        self.seat_map.grid(row=0, column=0, sticky="nsew")
        self.seat_map.set_availability(availability)

        footer = ttk.Frame(body)
        footer.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, textvariable=self.selection_var, style="Subtitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Button(footer, text="Reset pilihan", command=self.seat_map.clear_selection).grid(
            row=0, column=1, padx=(0, 8)
        )
        ttk.Button(footer, text="Tutup", command=self.destroy).grid(row=0, column=2)
        self.bind("<Escape>", lambda _: self.destroy())

    def _on_seats_changed(self, seat_ids: list[int]) -> None:
        if not seat_ids:
            self.selection_var.set("Klik kursi yang tersedia untuk memilih.")
            return
        labels = ", ".join(self.seat_map.selected_labels())
        total = self._base_price * len(seat_ids)
        self.selection_var.set(
            f"Kursi dipilih: {labels} ({len(seat_ids)} kursi)  •  Estimasi: Rp {total:,.0f}"
        )
