from cinema_ticketing.shared.views import ModuleView


class ReportView(ModuleView):
    def __init__(self, parent) -> None:
        super().__init__(
            parent,
            title="Laporan Penjualan",
            description="Pendapatan per periode, film terpopuler, dan okupansi kursi.",
        )
