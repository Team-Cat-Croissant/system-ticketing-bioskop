from psycopg.errors import UniqueViolation

from cinema_ticketing.core.exceptions import ConflictError
from cinema_ticketing.modules.customers.models import Customer
from cinema_ticketing.modules.customers.repository import CustomerRepository
from cinema_ticketing.shared.service import ReadService
from cinema_ticketing.shared.validators import normalize_email, normalize_phone, required_text


class CustomerService(ReadService[Customer]):
    repository_type = CustomerRepository

    def create(self, username: str, email: str, phone: str | None = None) -> Customer:
        """Service mengendalikan transaksi; repository menjalankan INSERT eksplisit."""
        username = required_text(username, "Username")
        email = normalize_email(email)
        phone = normalize_phone(phone)
        try:
            with self._database.transaction() as connection:
                return self.repository_type(connection).create(username, email, phone)
        except UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_customers_email":
                raise ConflictError("Email pelanggan sudah digunakan.") from exc
            if exc.diag.constraint_name == "uq_customers_username":
                raise ConflictError("Username pelanggan sudah digunakan.") from exc
            raise
