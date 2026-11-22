"""GUI Katalog Film dan wrapper tab Film & Jadwal; semua operasi melalui service domain."""

import tkinter as tk
from tkinter import messagebox, ttk

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.gui.pages.showtimes import ShowtimesPage
from cinema_ticketing.modules.movies.models import Movie
from cinema_ticketing.modules.movies.service import MovieService

PAGE_SIZE = 25
AGE_RATINGS = ["SU", "13+", "17+", "21+"]


class MoviesShowtimesPage(ttk.Frame):
    """Halaman gabungan Katalog Film dan Jadwal Tayang untuk menu Film & Jadwal."""

    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(self, text="Film & Jadwal", style="Title.TLabel").grid(row=0, sticky="w")
        ttk.Label(
            self,
            text="Kelola katalog film, jadwal tayang studio, dan ketersediaan kursi.",
            style="Subtitle.TLabel",
        ).grid(row=1, sticky="w", pady=(4, 14))

        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=2, sticky="nsew")

        self.movies_page = MoviesPage(self.notebook, app)
        self.showtimes_page = ShowtimesPage(self.notebook, app)
        self.notebook.add(self.movies_page, text="Katalog Film")
        self.notebook.add(self.showtimes_page, text="Jadwal Tayang")
        self.notebook.bind("<<NotebookTabChanged>>", lambda _: self.on_show())

    def on_show(self) -> None:
        current = self.notebook.select()
        if not current:
            return
        widget = self.notebook.nametowidget(current)
        on_show = getattr(widget, "on_show", None)
        if on_show is not None:
            on_show()


class MoviesPage(ttk.Frame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=20)
        self.app = app
        self.service = MovieService(app.database)
        self.offset = 0
        self._search = ""
        self._genre = ""
        self._active_only = True
        self._loaded = False
        self._rows: dict[int, Movie] = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        toolbar = ttk.Frame(self)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        toolbar.columnconfigure(1, weight=1)

        ttk.Label(toolbar, text="Judul:").grid(row=0, column=0, padx=(0, 6))
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var)
        search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        search_entry.bind("<Return>", lambda _: self.load(reset=True))

        ttk.Label(toolbar, text="Genre:").grid(row=0, column=2, padx=(0, 6))
        self.genre_var = tk.StringVar()
        genre_entry = ttk.Entry(toolbar, textvariable=self.genre_var, width=16)
        genre_entry.grid(row=0, column=3, padx=(0, 10))
        genre_entry.bind("<Return>", lambda _: self.load(reset=True))

        self.active_only_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            toolbar,
            text="Hanya aktif",
            variable=self.active_only_var,
            command=lambda: self.load(reset=True),
        ).grid(row=0, column=4, padx=(0, 10))

        ttk.Button(toolbar, text="Cari", command=lambda: self.load(reset=True)).grid(
            row=0, column=5
        )
        ttk.Button(toolbar, text="Reset", command=self.reset_search).grid(row=0, column=6, padx=8)
        ttk.Button(toolbar, text="Muat ulang", command=self.load).grid(row=0, column=7)
        ttk.Button(toolbar, text="+ Film", style="Accent.TButton", command=self.create_movie).grid(
            row=0, column=8, padx=(12, 0)
        )

        ttk.Label(
            self,
            text="Pencarian judul dan filter genre berlaku pada mode Hanya aktif.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(0, 10))

        self.table = DataTable(
            self,
            [
                ("id", "ID", 60),
                ("title", "Judul Film", 280),
                ("duration", "Durasi (menit)", 130),
                ("genre", "Genre", 160),
                ("rating", "Rating Usia", 110),
                ("status", "Status", 100),
            ],
        )
        self.table.grid(row=2, column=0, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _: self.edit_movie())

        actions = ttk.Frame(self)
        actions.grid(row=3, column=0, sticky="ew", pady=12)
        ttk.Button(actions, text="Edit Film", command=self.edit_movie).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(actions, text="Nonaktifkan Film", command=self.deactivate_movie).pack(
            side="left"
        )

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
        if not self._loaded:
            self.load()

    def load(self, *, reset: bool = False, offset: int | None = None) -> None:
        if self.app.tasks.busy:
            return
        search = self.search_var.get().strip() if reset else self._search
        genre = self.genre_var.get().strip() if reset else self._genre
        active_only = self.active_only_var.get()
        target_offset = 0 if reset else self.offset if offset is None else max(0, offset)

        def work():
            if active_only:
                return self.service.list_active(
                    genre=genre or None,
                    search=search or None,
                    limit=PAGE_SIZE + 1,
                    offset=target_offset,
                )
            return self.service.list(limit=PAGE_SIZE + 1, offset=target_offset)

        def show(rows):
            self._loaded = True
            self.offset = target_offset
            self._search = search
            self._genre = genre
            self._active_only = active_only
            self._rows = {row.id: row for row in rows[:PAGE_SIZE]}
            self.table.tree.delete(*self.table.tree.get_children())
            for movie in self._rows.values():
                self.table.tree.insert(
                    "",
                    "end",
                    iid=str(movie.id),
                    values=(
                        movie.id,
                        movie.title,
                        movie.duration_minutes,
                        movie.genre or "—",
                        movie.age_rating,
                        "Aktif" if movie.is_active else "Nonaktif",
                    ),
                )
            self.previous.state(["!disabled"] if target_offset else ["disabled"])
            self.next.state(["!disabled"] if len(rows) > PAGE_SIZE else ["disabled"])
            if rows:
                self.summary.set(
                    f"Film {target_offset + 1}–{target_offset + len(self._rows)}"
                    f"  •  Halaman {target_offset // PAGE_SIZE + 1}"
                )
            else:
                self.summary.set("Tidak ada film pada halaman ini.")

        self.app.tasks.submit(work, show)

    def reset_search(self) -> None:
        if not self.app.tasks.busy:
            self.search_var.set("")
            self.genre_var.set("")
            self.active_only_var.set(True)
            self.load(reset=True)

    def selected_movie(self) -> Movie | None:
        selection = self.table.tree.selection()
        if not selection:
            return None
        return self._rows.get(int(selection[0]))

    def create_movie(self) -> None:
        if not self.app.tasks.busy:
            MovieEditor(self)

    def edit_movie(self) -> None:
        movie = self.selected_movie()
        if movie is None:
            messagebox.showinfo("Pilih film", "Pilih film dari tabel terlebih dahulu.", parent=self)
            return
        if not self.app.tasks.busy:
            MovieEditor(self, movie)

    def deactivate_movie(self) -> None:
        movie = self.selected_movie()
        if movie is None:
            messagebox.showinfo("Pilih film", "Pilih film dari tabel terlebih dahulu.", parent=self)
            return
        if not movie.is_active:
            messagebox.showinfo("Sudah nonaktif", "Film ini sudah nonaktif.", parent=self)
            return
        if not messagebox.askyesno(
            "Konfirmasi nonaktifkan film",
            f"Nonaktifkan film '{movie.title}'?\n"
            "Jadwal tayang mendatang untuk film ini juga akan dibatalkan.",
            parent=self,
        ):
            return
        self.app.tasks.submit(
            lambda: self.service.deactivate(movie.id, cancel_upcoming_showtimes=True),
            lambda _: self.load(),
        )


class MovieEditor(tk.Toplevel):
    def __init__(self, page: MoviesPage, movie: Movie | None = None) -> None:
        super().__init__(page)
        self.page = page
        self.movie = movie
        self.title("Edit Film" if movie else "Tambah Film")
        self.geometry("500x340")
        self.minsize(460, 320)
        self.transient(page.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        body = ttk.Frame(self, padding=24)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)

        self.title_var = tk.StringVar(value=movie.title if movie else "")
        self.duration_var = tk.StringVar(value=str(movie.duration_minutes) if movie else "120")
        self.genre_var = tk.StringVar(value=(movie.genre or "") if movie else "")
        self.rating_var = tk.StringVar(value=movie.age_rating if movie else "SU")

        ttk.Label(body, text="Judul film *").grid(row=0, column=0, sticky="w", pady=8, padx=(0, 16))
        title_entry = ttk.Entry(body, textvariable=self.title_var)
        title_entry.grid(row=0, column=1, sticky="ew", pady=8)
        title_entry.focus_set()

        ttk.Label(body, text="Durasi (menit) *").grid(
            row=1, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Entry(body, textvariable=self.duration_var).grid(row=1, column=1, sticky="ew", pady=8)

        ttk.Label(body, text="Genre").grid(row=2, column=0, sticky="w", pady=8, padx=(0, 16))
        ttk.Entry(body, textvariable=self.genre_var).grid(row=2, column=1, sticky="ew", pady=8)

        ttk.Label(body, text="Rating usia *").grid(
            row=3, column=0, sticky="w", pady=8, padx=(0, 16)
        )
        ttk.Combobox(body, textvariable=self.rating_var, values=AGE_RATINGS, state="readonly").grid(
            row=3, column=1, sticky="ew", pady=8
        )

        ttk.Label(body, text="* Wajib diisi", style="Subtitle.TLabel").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=6
        )
        footer = ttk.Frame(body)
        footer.grid(row=5, column=0, columnspan=2, sticky="e", pady=12)
        ttk.Button(footer, text="Batal", command=self.close).pack(side="left", padx=8)
        ttk.Button(footer, text="Simpan", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        self.bind("<Escape>", lambda _: self.close())

    def save(self) -> None:
        if self.page.app.tasks.busy:
            return
        title = self.title_var.get()
        genre = self.genre_var.get().strip() or None
        age_rating = self.rating_var.get()
        try:
            duration_minutes = int(self.duration_var.get().strip())
        except ValueError:
            self.page.app.show_error(ValidationError("Durasi film harus berupa angka bulat."))
            return

        def work():
            if self.movie is None:
                return self.page.service.create(
                    title=title,
                    duration_minutes=duration_minutes,
                    genre=genre,
                    age_rating=age_rating,
                )
            return self.page.service.update(
                self.movie.id,
                title=title,
                duration_minutes=duration_minutes,
                genre=genre,
                age_rating=age_rating,
            )

        def saved(_):
            self.close()
            self.page.load()

        self.page.app.tasks.submit(work, saved)

    def close(self) -> None:
        if not self.page.app.tasks.busy:
            self.destroy()
