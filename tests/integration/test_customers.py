from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from psycopg.errors import CheckViolation

from cinema_ticketing.core.exceptions import ConflictError, NotFoundError
from cinema_ticketing.modules.customers.models import ProfileData
from cinema_ticketing.modules.customers.service import CustomerService, ProfileService

pytestmark = pytest.mark.integration


@pytest.fixture
def customer_services(database):
    return CustomerService(database), ProfileService(database)


def create_customer(service, *, profile=False):
    token = uuid4().hex
    if profile:
        return service.create_with_profile(
            token, f"{token}@example.com", profile=ProfileData(full_name="Nama awal")
        ).customer
    return service.create(token, f"{token}@example.com")


def test_customer_update_persists_normalized_fields_and_timestamp(database, customer_services):
    customers, _ = customer_services
    customer = create_customer(customers)
    with database.transaction() as connection:
        connection.execute(
            "UPDATE customers SET updated_at = '2000-01-01' WHERE customer_id = %s",
            (customer.id,),
        )
    email = f"{uuid4().hex}@example.com"
    updated = customers.update(customer.id, " Updated ", email.upper(), "+62 (812) 3456-7890")
    assert (updated.username, updated.email, updated.phone) == ("Updated", email, "+6281234567890")
    assert customers.get(customer.id) == updated
    assert updated.created_at == customer.created_at
    with database.transaction() as connection:
        assert connection.execute(
            "SELECT updated_at > '2000-01-01' FROM customers WHERE customer_id = %s",
            (customer.id,),
        ).fetchone()[0]
    assert customers.update(customer.id, "Updated", email).phone is None


@pytest.mark.parametrize("duplicate_field", ["username", "email"])
def test_duplicate_update_rolls_back_and_connection_remains_usable(
    customer_services, duplicate_field
):
    customers, _ = customer_services
    original = create_customer(customers, profile=True)
    other = create_customer(customers)
    before = customers.get_detail(original.id)
    with pytest.raises(ConflictError):
        customers.update_with_profile(
            original.id,
            other.username if duplicate_field == "username" else original.username,
            other.email if duplicate_field == "email" else original.email,
            profile=ProfileData(full_name="Tidak disimpan"),
        )
    assert customers.get_detail(original.id) == before


def test_profile_crud_and_one_profile_per_customer(customer_services):
    customers, profiles = customer_services
    customer = create_customer(customers)
    assert customers.get_detail(customer.id).profile is None
    profile = profiles.create(customer.id, ProfileData(full_name=" Yusep ", about=" Mahasiswa "))
    assert profiles.get_for_customer(customer.id) == profile
    assert (profile.full_name, profile.about) == ("Yusep", "Mahasiswa")
    with pytest.raises(ConflictError, match="profil"):
        profiles.create(customer.id, ProfileData())
    updated = profiles.update(customer.id, ProfileData(description=" PBO "))
    assert updated.id == profile.id
    assert (updated.full_name, updated.description, updated.about) == (None, "PBO", None)
    assert customers.get_detail(customer.id).profile == updated
    assert profiles.delete(customer.id) == updated
    with pytest.raises(NotFoundError):
        profiles.get_for_customer(customer.id)
    assert customers.get(customer.id) == customer


def test_combined_create_update_and_create_missing_profile(customer_services):
    customers, _ = customer_services
    token = uuid4().hex
    detail = customers.create_with_profile(
        token, f"{token}@example.com", profile=ProfileData(full_name=" Yusep ")
    )
    assert customers.get_detail(detail.customer.id) == detail
    changed = customers.update_with_profile(
        detail.customer.id, token, detail.customer.email, profile=ProfileData(about="Baru")
    )
    assert changed.profile.id == detail.profile.id
    assert customers.get_detail(detail.customer.id) == changed
    no_profile = create_customer(customers)
    added = customers.update_with_profile(
        no_profile.id, no_profile.username, no_profile.email, profile=ProfileData(full_name="Baru")
    )
    assert customers.get_detail(no_profile.id) == added


@pytest.mark.parametrize("operation", ["create", "update", "update_missing_profile"])
def test_second_table_failure_rolls_back_entire_service(database, customer_services, operation):
    customers, _ = customer_services
    customer = create_customer(customers, profile=operation == "update")
    before = customers.get_detail(customer.id)
    with database.transaction() as connection:
        connection.execute("""
            ALTER TABLE profile ADD CONSTRAINT test_reject_profile
            CHECK (full_name IS DISTINCT FROM 'rejected')
        """)
    token = uuid4().hex
    with pytest.raises(CheckViolation):
        if operation == "create":
            customers.create_with_profile(
                token, f"{token}@example.com", profile=ProfileData(full_name="rejected")
            )
        else:
            customers.update_with_profile(
                customer.id,
                token,
                f"{token}@example.com",
                profile=ProfileData(full_name="rejected"),
            )
    assert customers.find_by_email(f"{token}@example.com") is None
    assert customers.get_detail(customer.id) == before


def test_search_is_case_insensitive_literal_and_paginated(customer_services):
    customers, _ = customer_services
    token = uuid4().hex
    first = customers.create(f"{token}_%one", f"{uuid4().hex}@example.com")
    second = customers.create(f"{token}_%two", f"{uuid4().hex}@example.com")
    third = customers.create(f"{token}other", f"{uuid4().hex}@example.com")
    assert customers.search(token.upper()) == [first, second, third]
    assert customers.search(token, limit=1, offset=1) == [second]
    assert customers.search(f"{token}_%") == [first, second]
    assert customers.search(first.email.upper()) == [first]
    assert customers.find_by_email(f" {first.email.upper()} ") == first
    assert customers.search("' OR '1'='1") == []


def test_deactivate_preserves_profile_and_is_visible_in_all_reads(customer_services):
    customers, _ = customer_services
    customer = create_customer(customers, profile=True)
    profile = customers.get_detail(customer.id).profile
    inactive = customers.deactivate(customer.id)
    assert inactive.is_active is False
    assert customers.get(customer.id) == inactive
    assert customers.find_by_email(customer.email) == inactive
    assert inactive in customers.list()
    assert customers.get_detail(customer.id).profile == profile
    assert customers.get_detail(customer.id).customer == inactive
    assert customers.search(customer.username, active=True) == []
    assert customers.search(customer.username, active=False) == [inactive]
    assert customers.deactivate(customer.id) == inactive
    assert customers.activate(customer.id).is_active is True


def test_delete_customer_removes_profile(customer_services):
    customers, profiles = customer_services
    customer = create_customer(customers, profile=True)
    assert customers.delete(customer.id) == customer
    with pytest.raises(NotFoundError):
        customers.get(customer.id)
    with pytest.raises(NotFoundError):
        profiles.get_for_customer(customer.id)


def test_delete_customer_with_booking_rolls_back_profile_deletion(database, customer_services):
    customers, _ = customer_services
    customer = create_customer(customers, profile=True)
    before = customers.get_detail(customer.id)
    with database.transaction() as connection:
        booking_id = connection.execute(
            """
            INSERT INTO bookings (booking_code, customer_id, total_amount, expires_at)
            VALUES (%s, %s, 0, %s) RETURNING booking_id
            """,
            (uuid4().hex[:24], customer.id, datetime.now(UTC) + timedelta(minutes=15)),
        ).fetchone()[0]
    with pytest.raises(ConflictError, match="riwayat booking"):
        customers.delete(customer.id)
    assert customers.get_detail(customer.id) == before
    customers.deactivate(customer.id)
    with database.transaction() as connection:
        assert (
            connection.execute(
                "SELECT customer_id FROM bookings WHERE booking_id = %s", (booking_id,)
            ).fetchone()[0]
            == customer.id
        )


@pytest.mark.parametrize(
    "operation",
    [
        "get",
        "detail",
        "update",
        "delete",
        "deactivate",
        "activate",
        "combined",
        "profile_create",
        "profile_get",
        "profile_update",
        "profile_delete",
    ],
)
def test_missing_customer_returns_domain_error(customer_services, operation):
    customers, profiles = customer_services
    missing = 9223372036854775807
    actions = {
        "get": lambda: customers.get(missing),
        "detail": lambda: customers.get_detail(missing),
        "update": lambda: customers.update(missing, "user", "u@example.com"),
        "delete": lambda: customers.delete(missing),
        "deactivate": lambda: customers.deactivate(missing),
        "activate": lambda: customers.activate(missing),
        "combined": lambda: customers.update_with_profile(
            missing, "user", "u@example.com", profile=ProfileData()
        ),
        "profile_create": lambda: profiles.create(missing, ProfileData()),
        "profile_get": lambda: profiles.get_for_customer(missing),
        "profile_update": lambda: profiles.update(missing, ProfileData()),
        "profile_delete": lambda: profiles.delete(missing),
    }
    with pytest.raises(NotFoundError):
        actions[operation]()


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_missing_profile_for_existing_customer(customer_services, operation):
    customers, profiles = customer_services
    customer = create_customer(customers)
    with pytest.raises(NotFoundError):
        if operation == "update":
            profiles.update(customer.id, ProfileData())
        else:
            profiles.delete(customer.id)
