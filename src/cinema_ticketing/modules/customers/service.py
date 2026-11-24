from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg.errors import ForeignKeyViolation, UniqueViolation

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.customers.limits import CUSTOMER_SEARCH_MAX_LENGTH
from cinema_ticketing.modules.customers.models import Customer, CustomerDetail, Profile, ProfileData
from cinema_ticketing.modules.customers.repository import CustomerRepository, ProfileRepository
from cinema_ticketing.modules.customers.validators import (
    validate_customer,
    validate_id,
    validate_profile,
    validate_text,
)
from cinema_ticketing.shared.limits import DEFAULT_PAGE_SIZE
from cinema_ticketing.shared.service import ReadService
from cinema_ticketing.shared.validators import normalize_email, validate_limit, validate_pagination


@contextmanager
def _write_transaction(database: Database, permission: Permission) -> Iterator[Connection]:
    """Terjemahkan constraint setelah transaksi/savepoint selesai di-rollback."""
    try:
        with database.transaction(permission) as connection:
            yield connection
    except UniqueViolation as exc:
        messages = {
            "uq_customers_email": "Email pelanggan sudah digunakan.",
            "uq_customers_username": "Username pelanggan sudah digunakan.",
            "uq_profile_customer_id": "Pelanggan sudah memiliki profil.",
        }
        message = messages.get(exc.diag.constraint_name)
        if message is None:
            raise
        raise ConflictError(message) from exc
    except ForeignKeyViolation as exc:
        if exc.diag.constraint_name != "fk_bookings_customer_id_customers":
            raise
        raise ConflictError(
            "Pelanggan memiliki riwayat booking dan tidak dapat dihapus; gunakan deactivate()."
        ) from exc


def _require_customer(repository: CustomerRepository, customer_id: int) -> Customer:
    customer = repository.lock(customer_id)
    if customer is None:
        raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
    return customer


class CustomerService(ReadService[Customer]):
    repository_type = CustomerRepository
    read_permission = Permission.CUSTOMER_READ

    def get(self, entity_id: int) -> Customer:
        return super().get(validate_id(entity_id))

    def create(self, username: str, email: str, phone: str | None = None) -> Customer:
        values = validate_customer(username, email, phone)
        with _write_transaction(self._database, Permission.CUSTOMER_WRITE) as connection:
            return self.repository_type(connection).create(*values)

    def update(
        self, customer_id: int, username: str, email: str, phone: str | None = None
    ) -> Customer:
        """Ganti username/email/phone; phone=None menghapus nomor lama."""
        validate_id(customer_id)
        values = validate_customer(username, email, phone)
        with _write_transaction(self._database, Permission.CUSTOMER_WRITE) as connection:
            customer = self.repository_type(connection).update(customer_id, *values)
            if customer is None:
                raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
            return customer

    def delete(self, customer_id: int) -> Customer:
        """Hapus profil dan customer atomik; FK menjaga seluruh histori booking."""
        validate_id(customer_id)
        with _write_transaction(self._database, Permission.CUSTOMER_ADMIN) as connection:
            repository = self.repository_type(connection)
            customer = _require_customer(repository, customer_id)
            ProfileRepository(connection).delete_for_customer(customer_id)
            repository.delete(customer_id)
            return customer

    def set_active(self, customer_id: int, active: bool) -> Customer:
        validate_id(customer_id)
        if type(active) is not bool:
            raise ValidationError("Status aktif harus berupa boolean.")
        with _write_transaction(self._database, Permission.CUSTOMER_ADMIN) as connection:
            customer = self.repository_type(connection).set_active(customer_id, active)
            if customer is None:
                raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
            return customer

    def deactivate(self, customer_id: int) -> Customer:
        return self.set_active(customer_id, False)

    def activate(self, customer_id: int) -> Customer:
        return self.set_active(customer_id, True)

    def find_by_email(self, email: str) -> Customer | None:
        email = normalize_email(email)
        with self._database.transaction(Permission.CUSTOMER_READ) as connection:
            return self.repository_type(connection).find_by_email(email)

    def list_recent(self, *, limit: int = 5, active_only: bool = True) -> list[Customer]:
        """Mengambil daftar pelanggan terbaru untuk dropdown default."""
        limit = validate_limit(limit)
        with self._database.transaction(Permission.CUSTOMER_READ) as connection:
            return self.repository_type(connection).list_recent(
                limit=limit, active_only=active_only
            )

    def search(
        self,
        query: str,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
        active: bool | None = None,
    ) -> list[Customer]:
        query = validate_text(query, "Pencarian", max_length=CUSTOMER_SEARCH_MAX_LENGTH)
        validate_pagination(limit, offset)
        if active is not None and type(active) is not bool:
            raise ValidationError("Filter aktif harus boolean atau None.")
        with self._database.transaction(Permission.CUSTOMER_READ) as connection:
            return self.repository_type(connection).search(
                query, limit=limit, offset=offset, active=active
            )

    def get_detail(self, customer_id: int) -> CustomerDetail:
        validate_id(customer_id)
        with self._database.transaction(Permission.CUSTOMER_READ) as connection:
            detail = self.repository_type(connection).get_detail(customer_id)
            if detail is None:
                raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
            return detail

    def create_with_profile(
        self, username: str, email: str, phone: str | None = None, *, profile: ProfileData
    ) -> CustomerDetail:
        values = validate_customer(username, email, phone)
        profile = validate_profile(profile)
        with _write_transaction(self._database, Permission.CUSTOMER_WRITE) as connection:
            customer = self.repository_type(connection).create(*values)
            saved_profile = ProfileRepository(connection).create(customer.id, profile)
            return CustomerDetail(customer=customer, profile=saved_profile)

    def update_with_profile(
        self,
        customer_id: int,
        username: str,
        email: str,
        phone: str | None = None,
        *,
        profile: ProfileData,
    ) -> CustomerDetail:
        """Ganti data customer dan profil. Buat profil jika pelanggan belum memilikinya."""
        validate_id(customer_id)
        values = validate_customer(username, email, phone)
        profile = validate_profile(profile)
        with _write_transaction(self._database, Permission.CUSTOMER_WRITE) as connection:
            # UPDATE mengunci customer, sama seperti operasi tulis ProfileService.
            customer = self.repository_type(connection).update(customer_id, *values)
            if customer is None:
                raise NotFoundError(f"Pelanggan dengan ID {customer_id} tidak ditemukan.")
            profiles = ProfileRepository(connection)
            saved_profile = profiles.update(customer_id, profile)
            if saved_profile is None:
                saved_profile = profiles.create(customer_id, profile)
            return CustomerDetail(customer=customer, profile=saved_profile)


class ProfileService:
    """Operasi profil menggunakan customer_id, bukan profile_id."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def get_for_customer(self, customer_id: int) -> Profile:
        validate_id(customer_id)
        with self._database.transaction(Permission.CUSTOMER_READ) as connection:
            profile = ProfileRepository(connection).get_for_customer(customer_id)
            if profile is None:
                raise NotFoundError(f"Profil pelanggan {customer_id} tidak ditemukan.")
            return profile

    def create(self, customer_id: int, data: ProfileData) -> Profile:
        validate_id(customer_id)
        data = validate_profile(data)
        with _write_transaction(self._database, Permission.CUSTOMER_WRITE) as connection:
            _require_customer(CustomerRepository(connection), customer_id)
            return ProfileRepository(connection).create(customer_id, data)

    def update(self, customer_id: int, data: ProfileData) -> Profile:
        validate_id(customer_id)
        data = validate_profile(data)
        with _write_transaction(self._database, Permission.CUSTOMER_WRITE) as connection:
            _require_customer(CustomerRepository(connection), customer_id)
            profile = ProfileRepository(connection).update(customer_id, data)
            if profile is None:
                raise NotFoundError(f"Profil pelanggan {customer_id} tidak ditemukan.")
            return profile

    def delete(self, customer_id: int) -> Profile:
        validate_id(customer_id)
        with _write_transaction(self._database, Permission.CUSTOMER_ADMIN) as connection:
            _require_customer(CustomerRepository(connection), customer_id)
            profile = ProfileRepository(connection).delete_for_customer(customer_id)
            if profile is None:
                raise NotFoundError(f"Profil pelanggan {customer_id} tidak ditemukan.")
            return profile
