from cinema_ticketing.modules.customers.models import Customer, Profile
from cinema_ticketing.shared.repository import SQLRepository


class CustomerRepository(SQLRepository[Customer]):
    model = Customer
    get_query = """
        SELECT
            id, name, email, phone,
            is_active, created_at, updated_at
        FROM customers
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, name, email, phone,
            is_active, created_at, updated_at
        FROM customers
        ORDER BY id
        LIMIT %s OFFSET %s
    """

    def find_by_email(self, email: str) -> Customer | None:
        return self._fetch_one(
            """
            SELECT
                id, name, email, phone,
                is_active, created_at, updated_at
            FROM customers
            WHERE email = %s
            """,
            (email,),
        )

    def create(self, name: str, email: str, phone: str | None = None) -> Customer:
        customer = self._fetch_one(
            """
            INSERT INTO customers (name, email, phone)
            VALUES (%s, %s, %s)
            RETURNING
                id, name, email, phone,
                is_active, created_at, updated_at
            """,
            (name, email, phone),
        )
        if customer is None:
            raise RuntimeError("INSERT customer tidak mengembalikan data.")
        return customer


class ProfileRepository(SQLRepository[Profile]):
    model = Profile
    get_query = """
        SELECT
            id, customer_id, address, birth_date,
            created_at, updated_at
        FROM profile
        WHERE id = %s
    """
    list_query = """
        SELECT
            id, customer_id, address, birth_date,
            created_at, updated_at
        FROM profile
        ORDER BY id
        LIMIT %s OFFSET %s
    """
