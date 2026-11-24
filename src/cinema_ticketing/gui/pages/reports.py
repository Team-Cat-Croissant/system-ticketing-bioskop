"""Empat laporan agregasi dengan filter tanggal kalender WIB."""

import tkinter as tk
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from tkinter import ttk

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.gui import WIB
from cinema_ticketing.gui.components.table import DataTable
from cinema_ticketing.modules.reports.service import ReportService
from cinema_ticketing.modules.reports.validators import validate_report_range


@dataclass(frozen=True)
class ReportSpec:
    title: str
    method: str
    columns: list[tuple[str, str, int]]
    description: str


REPORTS = {
    "revenue": ReportSpec(
        "Pendapatan harian",
        "revenue_by_day",
        [
            ("day", "Tanggal (UTC)", 160),
            ("payments", "Payment sukses", 150),
            ("revenue", "Pendapatan (Rp)", 200),
        ],
        "Payment SUCCESS berdasarkan waktu bayar. Pengelompokan hari mengikuti UTC.",
    ),
    "tickets": ReportSpec(
        "Tiket per film",
        "tickets_per_movie",
        [
            ("id", "ID film", 80),
            ("title", "Film", 280),
            ("tickets", "Tiket terjual", 140),
            ("revenue", "Pendapatan tiket (Rp)", 200),
        ],
        "Tiket ISSUED berdasarkan tanggal jadwal tayang; film tanpa penjualan tetap ditampilkan.",
    ),
    "occupancy": ReportSpec(
        "Okupansi per jadwal",
        "occupancy_by_showtime",
        [
            ("id", "ID jadwal", 80),
            ("movie", "Film", 200),
            ("cinema", "Bioskop", 180),
            ("studio", "Studio", 120),
            ("starts", "Mulai (WIB)", 170),
            ("seats", "Kapasitas", 100),
            ("sold", "Tiket terjual", 120),
            ("ratio", "Okupansi", 100),
            ("capacity_source", "Data kapasitas", 155),
        ],
        "Kapasitas dihitung saat penayangan dimulai. Jadwal mendatang memakai kapasitas saat ini.",
    ),
    "payment_success": ReportSpec(
        "Keberhasilan pembayaran",
        "payment_success_ratio",
        [
            ("attempts", "Percobaan", 120),
            ("success", "SUCCESS", 110),
            ("failed", "FAILED", 110),
            ("pending", "PENDING", 110),
            ("ratio", "Keberhasilan", 150),
        ],
        "Seluruh percobaan berdasarkan waktu pencatatan payment; termasuk retry.",
    ),
}


def parse_report_dates(start: str, end: str) -> tuple[datetime, datetime]:
    """Ubah tanggal inklusif WIB menjadi rentang [start, end) untuk service."""
    try:
        first = date.fromisoformat(start.strip())
        last = date.fromisoformat(end.strip())
        start_time = datetime.combine(first, time.min, tzinfo=WIB)
        end_time = datetime.combine(last + timedelta(days=1), time.min, tzinfo=WIB)
    except (ValueError, OverflowError) as exc:
        raise ValidationError(
            "Isi tanggal awal/akhir yang valid dengan format YYYY-MM-DD."
        ) from exc
    return validate_report_range(start_time, end_time)


def render_report(key: str, data) -> tuple[list[tuple], str]:
    """Format hasil service; rasio tetap dihitung service, bukan GUI."""
    if key == "revenue":
        rows = [
            (row.day.astimezone(UTC).date().isoformat(), row.payment_count, f"{row.revenue:,.2f}")
            for row in data
        ]
        summary = f"Pendapatan: Rp {sum(row.revenue for row in data):,.2f}"
    elif key == "tickets":
        rows = [(row.movie_id, row.title, row.paid_tickets, f"{row.revenue:,.2f}") for row in data]
        summary = f"Tiket terjual: {sum(row.paid_tickets for row in data)}"
    elif key == "occupancy":
        sources = {
            "historical": "Saat mulai tayang",
            "current": "Saat ini",
            "unknown": "Tidak diketahui",
        }
        rows = [
            (
                row.showtime_id,
                row.movie_title,
                row.cinema_name,
                row.studio_name,
                row.starts_at.astimezone(WIB).strftime("%d-%m-%Y %H:%M"),
                row.total_seats if row.total_seats is not None else "—",
                row.sold_tickets,
                f"{row.occupancy_ratio:.2%}" if row.occupancy_ratio is not None else "—",
                sources[row.capacity_source],
            )
            for row in data
        ]
        summary = f"Jadwal: {len(data)}"
    else:
        rows = [
            (
                data.total_attempts,
                data.success_count,
                data.failed_count,
                data.pending_count,
                f"{data.success_ratio:.2%}",
            )
        ]
        summary = (
            f"Keberhasilan: {data.success_ratio:.2%} dari {data.total_attempts} percobaan"
            if data.total_attempts
            else "Belum ada percobaan pembayaran pada periode ini."
        )
    if not rows:
        summary = "Tidak ada data pada periode ini."
    return rows, summary


class ReportsPage(ttk.Frame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, padding=28)
        self.app = app
        self.service = ReportService(app.database)
        self._loaded = False
        self.columnconfigure(0, weight=1)
        self.rowconfigure(6, weight=1)
        ttk.Label(self, text="Laporan", style="Title.TLabel").grid(row=0, sticky="w")
        ttk.Label(
            self,
            text="Pendapatan, penjualan tiket, okupansi, dan keberhasilan pembayaran.",
            style="Subtitle.TLabel",
        ).grid(row=1, sticky="w", pady=(6, 20))
        filters = ttk.Frame(self)
        filters.grid(row=2, sticky="ew")
        filters.columnconfigure(0, weight=1)
        self.report_type = tk.StringVar(value=REPORTS["revenue"].title)
        ttk.Combobox(
            filters,
            textvariable=self.report_type,
            values=[spec.title for spec in REPORTS.values()],
            state="readonly",
            width=27,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 12))
        today = datetime.now(WIB).date()
        self.start_date = tk.StringVar(value=today.replace(day=1).isoformat())
        self.end_date = tk.StringVar(value=today.isoformat())
        for column, (label, variable) in enumerate(
            (("Dari", self.start_date), ("Sampai", self.end_date)), start=1
        ):
            group = ttk.Frame(filters)
            group.grid(row=0, column=column, padx=(0, 12))
            ttk.Label(group, text=label).pack(side="left", padx=(0, 6))
            entry = ttk.Entry(group, textvariable=variable, width=12)
            entry.pack(side="left")
            entry.bind("<Return>", lambda _: self.load())
        ttk.Button(filters, text="Tampilkan", style="Accent.TButton", command=self.load).grid(
            row=0, column=3
        )
        ttk.Label(
            self,
            text="Format YYYY-MM-DD • Zona waktu WIB • Tanggal akhir ikut dihitung.",
            style="Subtitle.TLabel",
        ).grid(row=3, sticky="w", pady=(6, 18))
        self.description = tk.StringVar(value="Pilih jenis dan periode laporan, lalu Tampilkan.")
        ttk.Label(self, textvariable=self.description, wraplength=750).grid(row=4, sticky="w")
        self.period = tk.StringVar()
        ttk.Label(self, textvariable=self.period, style="Subtitle.TLabel").grid(
            row=5, sticky="w", pady=(6, 12)
        )
        self.table = DataTable(self, REPORTS["revenue"].columns)
        self.table.grid(row=6, sticky="nsew")
        self.summary = tk.StringVar(value="Belum memuat laporan")
        ttk.Label(self, textvariable=self.summary).grid(row=7, sticky="w", pady=16)

    def on_show(self) -> None:
        if not self._loaded:
            self.load()

    def load(self) -> None:
        if self.app.tasks.busy:
            return
        try:
            start, end = parse_report_dates(self.start_date.get(), self.end_date.get())
            key = next(key for key, spec in REPORTS.items() if spec.title == self.report_type.get())
        except ValidationError as exc:
            self.app.show_error(exc)
            return
        except StopIteration:
            self.app.show_error(ValidationError("Pilih jenis laporan yang tersedia."))
            return
        spec = REPORTS[key]
        method = getattr(self.service, spec.method)

        def show(data):
            rows, summary = render_report(key, data)
            self.table.destroy()
            self.table = DataTable(self, spec.columns)
            self.table.grid(row=6, sticky="nsew")
            for row in rows:
                self.table.tree.insert("", "end", values=row)
            self.description.set(f"{spec.title} • {spec.description}")
            self.period.set(
                f"Periode: {start.date().isoformat()} s.d. "
                f"{(end - timedelta(days=1)).date().isoformat()} (WIB)"
            )
            self.summary.set(summary)
            self._loaded = True

        self.app.tasks.submit(lambda: method(start, end), show)
