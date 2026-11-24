"""Komponen denah kursi studio untuk halaman Bioskop, Jadwal, dan Booking."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from cinema_ticketing.gui.theme import ACCENT, BACKGROUND, INK, MUTED
from cinema_ticketing.modules.cinemas.models import Seat, StudioLayout
from cinema_ticketing.modules.movies.models import SeatAvailability, ShowtimeSeatAvailability

CLASS_COLORS = {
    "REGULAR": ("#e8f0fe", INK),
    "VIP": ("#fef3c7", "#92400e"),
    "SWEETBOX": ("#f3e8ff", "#6b21a8"),
}
RESERVED_COLOR = ("#cbd5e1", "#64748b")
SELECTED_COLOR = (ACCENT, "#ffffff")


class SeatMap(ttk.Frame):
    """Denah kursi studio berbasis baris; mendukung mode baca dan pilih kursi."""

    def __init__(
        self,
        parent,
        *,
        selectable: bool = False,
        on_selection_change: Callable[[list[int]], None] | None = None,
        max_selected: int | None = None,
        on_limit_reached: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.selectable = selectable
        self.on_selection_change = on_selection_change
        self._max_selected = max_selected
        self._on_limit_reached = on_limit_reached
        self._selected_ids: set[int] = set()
        self._seat_buttons: dict[int, tk.Button] = {}
        self._seat_styles: dict[int, tuple[str, str]] = {}
        self._seats: dict[int, Seat | SeatAvailability] = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self.info_var = tk.StringVar(value="Pilih studio atau jadwal untuk melihat denah kursi.")
        ttk.Label(self, textvariable=self.info_var, style="Subtitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8)
        )

        legend = ttk.Frame(self)
        legend.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        legend_items = [
            ("REGULAR", CLASS_COLORS["REGULAR"]),
            ("VIP", CLASS_COLORS["VIP"]),
            ("SWEETBOX", CLASS_COLORS["SWEETBOX"]),
            ("Terisi / Nonaktif", RESERVED_COLOR),
        ]
        if self.selectable:
            legend_items.append(("Dipilih", SELECTED_COLOR))
        for col, (label_text, (bg, fg)) in enumerate(legend_items):
            badge = tk.Label(
                legend,
                text=label_text,
                bg=bg,
                fg=fg,
                relief="solid",
                bd=1,
                padx=8,
                pady=2,
                font=("DejaVu Sans", 8),
            )
            badge.grid(row=0, column=col, padx=(0, 8))

        self.canvas = tk.Canvas(
            self, background="white", highlightthickness=1, highlightbackground="#d5dce6"
        )
        v_scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        h_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        self.canvas.grid(row=2, column=0, sticky="nsew")
        v_scroll.grid(row=2, column=1, sticky="ns")
        h_scroll.grid(row=3, column=0, sticky="ew")

        self.inner = tk.Frame(self.canvas, background="white", padx=16, pady=16)
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind(
            "<Configure>",
            lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.clear()

    def clear(self, message: str = "Pilih studio atau jadwal untuk melihat denah kursi.") -> None:
        self._selected_ids.clear()
        self._seat_buttons.clear()
        self._seat_styles.clear()
        self._seats.clear()
        for child in self.inner.winfo_children():
            child.destroy()
        self.info_var.set(message)
        tk.Label(
            self.inner,
            text=message,
            background="white",
            foreground=MUTED,
            font=("DejaVu Sans", 10),
        ).pack(anchor="w", padx=8, pady=8)
        self._notify_selection()

    def set_layout(self, layout: StudioLayout) -> None:
        self.info_var.set(
            f"Studio: {layout.studio.studio_name} ({layout.studio.studio_type})  •  "
            f"Kapasitas aktif: {layout.total_capacity} kursi"
        )
        self._render_rows(layout.rows, availability_mode=False)

    def set_availability(self, availability: ShowtimeSeatAvailability) -> None:
        self.info_var.set(
            f"Total kursi: {availability.total_seats}  •  "
            f"Tersedia: {availability.available_seats}  •  "
            f"Terisi: {availability.reserved_seats}"
        )
        self._render_rows(availability.rows, availability_mode=True)

    def selected_seat_ids(self) -> list[int]:
        return sorted(self._selected_ids)

    def selected_seats(self) -> list[Seat | SeatAvailability]:
        return sorted(
            (self._seats[sid] for sid in self._selected_ids if sid in self._seats),
            key=lambda s: (s.seat_row, s.seat_number),
        )

    def selected_labels(self) -> list[str]:
        return [f"{seat.seat_row}{seat.seat_number}" for seat in self.selected_seats()]

    def clear_selection(self) -> None:
        if not self._selected_ids:
            return
        for seat_id in list(self._selected_ids):
            if seat_id in self._seat_buttons:
                bg, fg = self._seat_styles[seat_id]
                self._seat_buttons[seat_id].configure(
                    bg=bg, fg=fg, activebackground=bg, activeforeground=fg
                )
        self._selected_ids.clear()
        self._notify_selection()

    def _render_rows(
        self,
        rows: dict[str, list[Seat]] | dict[str, list[SeatAvailability]],
        *,
        availability_mode: bool,
    ) -> None:
        self._selected_ids.clear()
        self._seat_buttons.clear()
        self._seat_styles.clear()
        self._seats.clear()
        for child in self.inner.winfo_children():
            child.destroy()

        if not rows:
            message = "Belum ada kursi aktif pada studio ini."
            tk.Label(
                self.inner,
                text=message,
                background="white",
                foreground=MUTED,
                font=("DejaVu Sans", 10),
            ).pack(anchor="w", padx=8, pady=8)
            self._notify_selection()
            return

        screen = tk.Label(
            self.inner,
            text="LAYAR BIOSKOP",
            background=BACKGROUND,
            foreground=MUTED,
            font=("DejaVu Sans", 9, "bold"),
            relief="ridge",
            bd=1,
            pady=4,
        )
        screen.pack(fill="x", pady=(0, 14))

        grid_frame = tk.Frame(self.inner, background="white")
        grid_frame.pack(anchor="center")

        for row_idx, (row_label, seats) in enumerate(rows.items()):
            tk.Label(
                grid_frame,
                text=row_label,
                background="white",
                foreground=INK,
                font=("DejaVu Sans", 10, "bold"),
                width=3,
            ).grid(row=row_idx, column=0, padx=(0, 10), pady=4)

            for col_idx, seat in enumerate(seats, start=1):
                is_unavailable = (
                    seat.is_reserved if availability_mode else not getattr(seat, "is_active", True)
                )
                if is_unavailable:
                    bg, fg = RESERVED_COLOR
                else:
                    bg, fg = CLASS_COLORS.get(seat.seat_class, CLASS_COLORS["REGULAR"])

                self._seat_styles[seat.seat_id] = (bg, fg)
                self._seats[seat.seat_id] = seat
                clickable = self.selectable and not is_unavailable
                btn = tk.Button(
                    grid_frame,
                    text=f"{seat.seat_row}{seat.seat_number}",
                    width=5,
                    bg=bg,
                    fg=fg,
                    activebackground=bg,
                    activeforeground=fg,
                    relief="solid",
                    bd=1,
                    font=("DejaVu Sans", 9),
                    cursor="hand2" if clickable else "",
                    state="normal" if clickable else "disabled",
                    disabledforeground=fg,
                    command=lambda sid=seat.seat_id: self._toggle_seat(sid),
                )
                btn.grid(row=row_idx, column=col_idx, padx=3, pady=4)
                self._seat_buttons[seat.seat_id] = btn

        self._notify_selection()

    def _toggle_seat(self, seat_id: int) -> None:
        if not self.selectable or seat_id not in self._seat_buttons:
            return
        btn = self._seat_buttons[seat_id]
        if seat_id in self._selected_ids:
            self._selected_ids.remove(seat_id)
            bg, fg = self._seat_styles[seat_id]
        else:
            if self._max_selected is not None and len(self._selected_ids) >= self._max_selected:
                if self._on_limit_reached is not None:
                    self._on_limit_reached()
                return
            self._selected_ids.add(seat_id)
            bg, fg = SELECTED_COLOR
        btn.configure(bg=bg, fg=fg, activebackground=bg, activeforeground=fg)
        self._notify_selection()

    def _notify_selection(self) -> None:
        if self.on_selection_change is not None:
            self.on_selection_change(self.selected_seat_ids())
