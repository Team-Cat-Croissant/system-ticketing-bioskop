from datetime import datetime
from decimal import Decimal

from cinema_ticketing.core.enums import PaymentStatus
from cinema_ticketing.modules.payments.models import Payment
from cinema_ticketing.shared.limits import DEFAULT_PAGE_SIZE
from cinema_ticketing.shared.repository import SQLRepository
from cinema_ticketing.shared.validators import validate_pagination

PAYMENT_COLUMNS = """
    payment_id, booking_id, provider_reference,
    payment_method, amount, status,
    paid_at, created_at
"""


class PaymentRepository(SQLRepository[Payment]):
    model = Payment
    get_query = f"""
        SELECT {PAYMENT_COLUMNS}
        FROM payments
        WHERE payment_id = %s
    """
    list_query = f"""
        SELECT {PAYMENT_COLUMNS}
        FROM payments
        ORDER BY payment_id
        LIMIT %s OFFSET %s
    """

    def create(
        self,
        booking_id: int,
        provider_reference: str,
        payment_method: str,
        amount: Decimal,
        status: PaymentStatus,
        *,
        paid_at: datetime | None = None,
    ) -> Payment:
        payment = self._fetch_one(
            f"""
            INSERT INTO payments (
                booking_id, provider_reference, payment_method, amount, status, paid_at
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING {PAYMENT_COLUMNS}
            """,
            (booking_id, provider_reference, payment_method, amount, status.value, paid_at),
        )
        if payment is None:
            raise RuntimeError("INSERT payments tidak mengembalikan data.")
        return payment

    def list_by_booking(
        self,
        booking_id: int,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> list[Payment]:
        validate_pagination(limit, offset)
        return self._fetch_all(
            f"""
            SELECT {PAYMENT_COLUMNS}
            FROM payments
            WHERE booking_id = %s
            ORDER BY payment_id DESC
            LIMIT %s OFFSET %s
            """,
            (booking_id, limit, offset),
        )

    def get_success_by_booking(self, booking_id: int) -> Payment | None:
        return self._fetch_one(
            f"""
            SELECT {PAYMENT_COLUMNS}
            FROM payments
            WHERE booking_id = %s AND status = %s
            ORDER BY payment_id
            LIMIT 1
            """,
            (booking_id, PaymentStatus.SUCCESS.value),
        )
