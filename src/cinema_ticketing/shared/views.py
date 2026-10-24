from tkinter import ttk


class ModuleView(ttk.Frame):
    """Tampilan dasar untuk modul yang belum diimplementasikan."""

    def __init__(self, parent, *, title: str, description: str) -> None:
        super().__init__(parent, padding=24)
        ttk.Label(self, text=title, font=("TkDefaultFont", 18, "bold")).pack(anchor="w")
        ttk.Label(self, text=description, wraplength=650).pack(anchor="w", pady=12)
        ttk.Label(
            self,
            text="Kerangka modul tersedia. Form dan aturan bisnis dilanjutkan oleh pemilik modul.",
            wraplength=650,
        ).pack(anchor="w")
