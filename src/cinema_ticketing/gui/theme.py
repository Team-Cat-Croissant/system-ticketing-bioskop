"""Tema bersama untuk seluruh halaman desktop."""

from tkinter import ttk

BACKGROUND = "#f3f5f9"
INK = "#17243b"
MUTED = "#59677e"
ACCENT = "#2455c7"


def configure_theme(root) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(background=BACKGROUND)
    root.option_add("*Text.Font", "{DejaVu Sans} 10")
    style.configure(".", font=("DejaVu Sans", 10))
    style.configure("TFrame", background=BACKGROUND)
    style.configure("TLabel", background=BACKGROUND, foreground=INK)
    style.configure("Title.TLabel", font=("DejaVu Sans", 22, "bold"))
    style.configure("Subtitle.TLabel", foreground=MUTED)
    style.configure("TButton", padding=(12, 8))
    style.configure("Accent.TButton", background=ACCENT, foreground="white")
    style.map("Accent.TButton", background=[("active", "#193f99")])
    style.configure("Nav.TButton", anchor="w", padding=(16, 12))
    style.configure("Selected.Nav.TButton", background=ACCENT, foreground="white")
    style.configure("Treeview", rowheight=32, background="white", fieldbackground="white")
    style.configure("Treeview.Heading", font=("DejaVu Sans", 10, "bold"), padding=8)
    style.configure("TLabelframe", background=BACKGROUND)
    style.configure("TLabelframe.Label", background=BACKGROUND, foreground=INK)
    style.configure("TCheckbutton", background=BACKGROUND)
