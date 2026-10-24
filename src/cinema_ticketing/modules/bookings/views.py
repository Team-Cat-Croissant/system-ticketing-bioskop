from cinema_ticketing.shared.views import ModuleView


class BookingView(ModuleView):
    def __init__(self, parent) -> None:
        super().__init__(
            parent,
            title="Booking & Ticket",
            description=(
                "Reservasi kursi, kode booking, pembatalan, kedaluwarsa, dan transaksi ACID."
            ),
        )
