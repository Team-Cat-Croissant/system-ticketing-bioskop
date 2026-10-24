from cinema_ticketing.shared.views import ModuleView


class PaymentView(ModuleView):
    def __init__(self, parent) -> None:
        super().__init__(
            parent,
            title="Checkout / Payment",
            description=(
                "Simulasi pembayaran dan pembaruan atomik status payment, booking, serta ticket."
            ),
        )
