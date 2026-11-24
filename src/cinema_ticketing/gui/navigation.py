"""Registry halaman: anggota menambahkan PageSpec tanpa mengubah kerangka GUI."""

from collections.abc import Callable
from dataclasses import dataclass
from tkinter import ttk
from typing import Any

from cinema_ticketing.core.access import Permission


@dataclass(frozen=True)
class PageSpec:
    key: str
    title: str
    factory: Callable[[ttk.Frame, Any], ttk.Frame]
    permission: Permission


class Navigation(ttk.Frame):
    def __init__(self, parent, container, app) -> None:
        super().__init__(parent, padding=16)
        self.container = container
        self.app = app
        self._specs: dict[str, PageSpec] = {}
        self._pages: dict[str, ttk.Frame] = {}
        self._buttons: dict[str, ttk.Button] = {}
        ttk.Label(self, text="CINEMA", font=("DejaVu Sans", 18, "bold")).pack(anchor="w")
        ttk.Label(self, text="Ticketing Management", style="Subtitle.TLabel").pack(
            anchor="w", pady=(4, 32)
        )

    def register(self, spec: PageSpec) -> None:
        if spec.key in self._specs:
            raise ValueError(f"Halaman {spec.key!r} sudah terdaftar.")
        self._specs[spec.key] = spec
        button = ttk.Button(
            self, text=spec.title, style="Nav.TButton", command=lambda: self.show(spec.key)
        )
        button.pack(fill="x", pady=4)
        self._buttons[spec.key] = button

    def show(self, key: str) -> None:
        spec = self._specs.get(key)
        if self.app.tasks.busy or spec is None or not self.app.can(spec.permission):
            return
        if key not in self._pages:
            self._pages[key] = spec.factory(self.container, self.app)
            self._pages[key].grid(row=0, column=0, sticky="nsew")
        for page_key, button in self._buttons.items():
            button.configure(style="Selected.Nav.TButton" if page_key == key else "Nav.TButton")
        page = self._pages[key]
        page.tkraise()
        on_show = getattr(page, "on_show", None)
        if on_show is not None:
            on_show()
