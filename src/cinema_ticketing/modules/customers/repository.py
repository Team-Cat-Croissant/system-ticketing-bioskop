from psycopg.rows import dict_row

from cinema_ticketing.modules.customers.models import Customer, CustomerDetail, Profile, ProfileData
from cinema_ticketing.shared.limits import DEFAULT_PAGE_SIZE
from cinema_ticketing.shared.repository import SQLRepository
from cinema_ticketing.shared.validators import validate_pagination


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

    def get_for_share(self, customer_id: int) -> Customer | None:
        return self._fetch_one(f"{self.get_query} FOR SHARE", (customer_id,))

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

    def list_recent(self, *, limit: int = 5, active_only: bool = True) -> list[Customer]:
        """Mengambil daftar pelanggan terbaru (diurutkan berdasarkan customer_id DESC)."""
        validate_pagination(limit, 0)
        clauses = []
        if active_only:
            clauses.append("is_active = TRUE")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return self._fetch_all(
            f"""
            SELECT customer_id, username, email, phone, created_at, is_active
            FROM customers
            {where}
            ORDER BY customer_id DESC
            LIMIT %s
            """,
            (limit,),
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

    def update(
        self, customer_id: int, username: str, email: str, phone: str | None
    ) -> Customer | None:
        return self._fetch_one(
            """
            UPDATE customers
            SET username = %s, email = %s, phone = %s, updated_at = NOW()
            WHERE customer_id = %s
            RETURNING customer_id, username, email, phone, created_at, is_active
            """,
            (username, email, phone, customer_id),
        )

    def set_active(self, customer_id: int, active: bool) -> Customer | None:
        return self._fetch_one(
            """
            UPDATE customers SET is_active = %s, updated_at = NOW()
            WHERE customer_id = %s
            RETURNING customer_id, username, email, phone, created_at, is_active
            """,
            (active, customer_id),
        )

    def lock(self, customer_id: int) -> Customer | None:
        return self._fetch_one(
            """
            SELECT customer_id, username, email, phone, created_at, is_active
            FROM customers WHERE customer_id = %s FOR UPDATE
            """,
            (customer_id,),
        )

    def delete(self, customer_id: int) -> Customer | None:
        return self._fetch_one(
            """
            DELETE FROM customers WHERE customer_id = %s
            RETURNING customer_id, username, email, phone, created_at, is_active
            """,
            (customer_id,),
        )

    def search(
        self,
        query: str,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
        active: bool | None = None,
    ) -> list[Customer]:
        validate_pagination(limit, offset)
        # strpos memperlakukan %, _ dan backslash sebagai karakter pencarian literal.
        return self._fetch_all(
            """
            SELECT customer_id, username, email, phone, created_at, is_active
            FROM customers
            WHERE (strpos(lower(username), lower(%s)) > 0
                   OR strpos(lower(email), lower(%s)) > 0)
              AND (%s::boolean IS NULL OR is_active = %s)
            ORDER BY customer_id LIMIT %s OFFSET %s
            """,
            (query, query, active, active, limit, offset),
        )

    def get_detail(self, customer_id: int) -> CustomerDetail | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT c.customer_id, c.username, c.email, c.phone,
                       c.created_at, c.is_active, p.profile_id, p.full_name,
                       p.description, p.about, p.created_at AS profile_created_at
                FROM customers c LEFT JOIN profile p ON p.customer_id = c.customer_id
                WHERE c.customer_id = %s
                """,
                (customer_id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        customer = Customer(
            **{
                key: row[key]
                for key in ("customer_id", "username", "email", "phone", "created_at", "is_active")
            }
        )
        profile = None
        if row["profile_id"] is not None:
            profile = Profile(
                profile_id=row["profile_id"],
                customer_id=row["customer_id"],
                full_name=row["full_name"],
                description=row["description"],
                about=row["about"],
                created_at=row["profile_created_at"],
            )
        return CustomerDetail(customer=customer, profile=profile)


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

    def get_for_customer(self, customer_id: int) -> Profile | None:
        return self._fetch_one(
            """
            SELECT profile_id, customer_id, full_name, description, about, created_at
            FROM profile WHERE customer_id = %s
            """,
            (customer_id,),
        )

    def create(self, customer_id: int, data: ProfileData) -> Profile:
        profile = self._fetch_one(
            """
            INSERT INTO profile (customer_id, full_name, description, about)
            VALUES (%s, %s, %s, %s)
            RETURNING profile_id, customer_id, full_name, description, about, created_at
            """,
            (customer_id, data.full_name, data.description, data.about),
        )
        if profile is None:
            raise RuntimeError("INSERT profile tidak mengembalikan data.")
        return profile

    def update(self, customer_id: int, data: ProfileData) -> Profile | None:
        return self._fetch_one(
            """
            UPDATE profile
            SET full_name = %s, description = %s, about = %s, updated_at = NOW()
            WHERE customer_id = %s
            RETURNING profile_id, customer_id, full_name, description, about, created_at
            """,
            (data.full_name, data.description, data.about, customer_id),
        )

    def delete_for_customer(self, customer_id: int) -> Profile | None:
        return self._fetch_one(
            """
            DELETE FROM profile WHERE customer_id = %s
            RETURNING profile_id, customer_id, full_name, description, about, created_at
            """,
            (customer_id,),
        )
