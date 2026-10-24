from cinema_ticketing.shared.views import ModuleView


class CinemaView(ModuleView):
    def __init__(self, parent) -> None:
        super().__init__(
            parent,
            title="Cinema & Studio",
            description="Cabang bioskop, studio, konfigurasi kursi, dan layout tempat duduk.",
        )
