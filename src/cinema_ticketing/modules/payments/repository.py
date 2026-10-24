from cinema_ticketing.modules.payments.models import Payment
from cinema_ticketing.shared.repository import SQLAlchemyRepository


class PaymentRepository(SQLAlchemyRepository[Payment]):
    model = Payment
