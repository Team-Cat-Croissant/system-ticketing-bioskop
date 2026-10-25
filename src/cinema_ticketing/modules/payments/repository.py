from cinema_ticketing.modules.payments.models import Payment
from cinema_ticketing.shared.repository import SQLRepository


class PaymentRepository(SQLRepository[Payment]):
    model = Payment
    get_query = """
        SELECT
            payment_id, booking_id, provider_reference,
            payment_method, amount, status,
            paid_at, created_at
        FROM payments
        WHERE payment_id = %s
    """
    list_query = """
        SELECT
            payment_id, booking_id, provider_reference,
            payment_method, amount, status,
            paid_at, created_at
        FROM payments
        ORDER BY payment_id
        LIMIT %s OFFSET %s
    """
