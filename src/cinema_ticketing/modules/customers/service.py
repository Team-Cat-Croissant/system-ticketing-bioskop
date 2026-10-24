from sqlalchemy.exc import IntegrityError

from cinema_ticketing.core.exceptions import ConflictError
from cinema_ticketing.database.session import Database
from cinema_ticketing.modules.customers.models import Customer
from cinema_ticketing.modules.customers.repository import CustomerRepository
from cinema_ticketing.shared.service import ReadService
from cinema_ticketing.shared.validators import normalize_email, normalize_phone, required_text


class CustomerService(ReadService[Customer]):
    repository_type = CustomerRepository

    def __init__(self, database: Database) -> None:
        super().__init__(database)

    def create(self, name: str, email: str, phone: str | None = None) -> Customer:
        """Contoh mutasi service; operasi profile dapat memakai session yang sama."""
        customer = Customer(
            name=required_text(name, "Nama"),
            email=normalize_email(email),
            phone=normalize_phone(phone),
        )
        try:
            with self._database.transaction() as session:
                repository = self.repository_type(session)
                if repository.find_by_email(customer.email):
                    raise ConflictError("Email pelanggan sudah digunakan.")
                repository.add(customer)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise ConflictError("Email pelanggan sudah digunakan.") from exc
            raise
        return customer
