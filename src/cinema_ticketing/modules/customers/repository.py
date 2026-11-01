from cinema_ticketing.modules.customers.models import Customer, Profile
from cinema_ticketing.shared.repository import SQLRepository


class CustomerRepository(SQLRepository[Customer]):
    model = Customer
    get_query = """
        SELECT
            customer_id, username, email,
            phone, created_at, is_active
        FROM customers
        WHERE customer_id = %s
    """
    list_query = """
        SELECT
            customer_id, username, email,
            phone, created_at, is_active
        FROM customers
        ORDER BY customer_id
        LIMIT %s OFFSET %s
    """

    def find_by_email(self, email: str) -> Customer | None:
        return self._fetch_one(
            """
            SELECT
                customer_id, username, email,
                phone, created_at, is_active
            FROM customers
            WHERE email = %s
            """,
            (email,),
        )

    def create(self, username: str, email: str, phone: str | None = None) -> Customer:
        customer = self._fetch_one(
            """
            INSERT INTO customers (username, email, phone)
            VALUES (%s, %s, %s)
            RETURNING
                customer_id, username, email,
                phone, created_at, is_active
            """,
            (username, email, phone),
        )
        if customer is None:
            raise RuntimeError("INSERT customer tidak mengembalikan data.")
        return customer


class ProfileRepository(SQLRepository[Profile]):
    model = Profile
    get_query = """
        SELECT
            profile_id, customer_id, full_name,
            description, about, created_at
        FROM profile
        WHERE profile_id = %s
    """
    list_query = """
        SELECT
            profile_id, customer_id, full_name,
            description, about, created_at
        FROM profile
        ORDER BY profile_id
        LIMIT %s OFFSET %s
    """
