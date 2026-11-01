"""Demo customer/profile dalam transaksi yang selalu di-rollback, tanpa menyimpan data demo."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import uuid4

from psycopg import Connection

from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import ConflictError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.customers.models import ProfileData
from cinema_ticketing.modules.customers.service import CustomerService, ProfileService


class DemoDatabase(Database):
    """Semua service memakai savepoint pada koneksi demo yang sama."""

    def __init__(self, settings: Settings, connection: Connection) -> None:
        super().__init__(settings)
        self._connection = connection

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        with self._connection.transaction():
            yield self._connection


def demo(database: Database) -> None:
    customers = CustomerService(database)
    profiles = ProfileService(database)
    token = f"demo_{uuid4().hex[:12]}"
    detail = customers.create_with_profile(
        token,
        f"{token}@example.com",
        "+6281234567890",
        profile=ProfileData(full_name=" Yusep ", about="Mahasiswa PBO"),
    )
    customer_id = detail.customer.id
    print("1. Customer dan profil dibuat atomik:", customers.get_detail(customer_id))
    detail = customers.update_with_profile(
        customer_id,
        token,
        detail.customer.email,
        profile=ProfileData(full_name="Yusep", about="PBO"),
    )
    print("2. Update gabungan:", detail)
    print("3. Pencarian:", customers.search(token.upper(), limit=5))
    print("4. Nonaktif:", customers.deactivate(customer_id))
    print("5. Aktif kembali:", customers.activate(customer_id))
    try:
        profiles.create(customer_id, ProfileData())
    except ConflictError as exc:
        print("6. Profil ganda ditolak; transaksi di-rollback:", exc)
    print("   Profil semula tetap tersedia:", profiles.get_for_customer(customer_id))
    profiles.delete(customer_id)
    profiles.create(customer_id, ProfileData(full_name="Yusep"))
    print("7. Hapus dan buat ulang profil berhasil.")
    customers.delete(customer_id)
    print("8. Customer beserta profil dihapus.")


def main() -> None:
    settings = Settings.from_env()
    with Database(settings).transaction() as connection:
        with connection.transaction(force_rollback=True):
            demo(DemoDatabase(settings, connection))
    print("Demo selesai. Seluruh perubahan demo di-rollback; nomor sequence dapat bertambah.")


if __name__ == "__main__":
    main()
