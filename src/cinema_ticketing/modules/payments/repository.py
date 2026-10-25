from cinema_ticketing.modules.payments.models import Payment
from cinema_ticketing.shared.repository import SQLRepository


class PaymentRepository(SQLRepository[Payment]):
    model = Payment
    get_query = """
        SELECT
            id, booking_id, reference, method,
            amount, status, created_at, updated_at
        FROM payments
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, booking_id, reference, method,
            amount, status, created_at, updated_at
        FROM payments
        ORDER BY id
        LIMIT %s OFFSET %s
    """
