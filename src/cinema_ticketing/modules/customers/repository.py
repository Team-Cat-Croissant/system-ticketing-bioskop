from sqlalchemy import select

from cinema_ticketing.modules.customers.models import Customer, Profile
from cinema_ticketing.shared.repository import SQLAlchemyRepository


class CustomerRepository(SQLAlchemyRepository[Customer]):
    model = Customer

    def find_by_email(self, email: str) -> Customer | None:
        return self._session.scalar(select(Customer).where(Customer.email == email))


class ProfileRepository(SQLAlchemyRepository[Profile]):
    model = Profile
