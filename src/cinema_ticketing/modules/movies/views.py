from cinema_ticketing.shared.views import ModuleView


class MovieView(ModuleView):
    def __init__(self, parent) -> None:
        super().__init__(
            parent,
            title="Movie & Showtime",
            description="Katalog film, jadwal tayang, harga dasar, dan validasi bentrok jadwal.",
        )
