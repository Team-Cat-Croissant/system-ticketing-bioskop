from unittest.mock import MagicMock, Mock

import pytest

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.modules.customers import service as customer_module
from cinema_ticketing.modules.customers.models import ProfileData
from cinema_ticketing.modules.customers.repository import CustomerRepository
from cinema_ticketing.modules.customers.service import CustomerService, ProfileService
from cinema_ticketing.modules.customers.validators import (
    validate_customer,
    validate_id,
    validate_profile,
)


def test_customer_input_normalizes_and_accepts_column_boundaries():
    assert validate_customer(" user ", " USER@Example.COM ", "+62 (812) 3456-7890") == (
        "user",
        "user@example.com",
        "+6281234567890",
    )
    email = "a" * 148 + "@example.com"
    assert validate_customer("u" * 120, email, None) == ("u" * 120, email, None)


@pytest.mark.parametrize(
    "username,email,phone",
    [
        (" ", "u@example.com", None),
        ("u" * 121, "u@example.com", None),
        (None, "u@example.com", None),
        ("u\x00", "u@example.com", None),
        ("u", "a" * 149 + "@example.com", None),
        ("u", None, None),
        ("u", "invalid", None),
        ("u", "u@example.com", 1234567890),
        ("u", "u@example.com", "123"),
        ("u", "u@example.com", "12345678\x00"),
    ],
)
def test_invalid_customer_input(username, email, phone):
    with pytest.raises(ValidationError):
        validate_customer(username, email, phone)


def test_profile_normalizes_optional_fields_and_column_boundaries():
    assert validate_profile(ProfileData(full_name=" Yusep ", description=" ")) == ProfileData(
        full_name="Yusep"
    )
    data = ProfileData(full_name="n" * 120, description="d" * 120, about="a" * 200)
    assert validate_profile(data) == data


def test_customer_service_and_repository_list_recent():
    conn = Mock()
    repo = CustomerRepository(conn)
    repo._fetch_all = Mock(return_value=[])

    repo.list_recent(limit=5, active_only=True)
    assert repo._fetch_all.called
    query, params = repo._fetch_all.call_args[0]
    assert "ORDER BY customer_id DESC" in query
    assert "is_active = TRUE" in query
    assert params == (5,)

    db = MagicMock()
    db.transaction.return_value.__enter__.return_value = conn
    service = CustomerService(db)
    mock_repo = Mock()
    service.repository_type = Mock(return_value=mock_repo)

    service.list_recent(limit=5, active_only=True)
    mock_repo.list_recent.assert_called_with(limit=5, active_only=True)


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        ProfileData(full_name="n" * 121),
        ProfileData(description="d" * 121),
        ProfileData(about="a" * 201),
        ProfileData(full_name=12),
        ProfileData(about="a\x00"),
    ],
)
def test_invalid_profile_input(data):
    with pytest.raises(ValidationError):
        validate_profile(data)


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "1", None, 2**63])
def test_invalid_customer_id(value):
    with pytest.raises(ValidationError):
        validate_id(value)


class NoDatabase:
    def transaction(self):
        raise AssertionError("Input tidak valid harus ditolak sebelum membuka database.")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"limit": 0},
        {"limit": 1001},
        {"limit": True},
        {"limit": 1.5},
        {"limit": "10"},
        {"limit": None},
        {"offset": -1},
        {"offset": 2**63},
        {"offset": False},
        {"offset": 1.5},
        {"offset": "0"},
        {"offset": None},
    ],
)
@pytest.mark.parametrize("operation", ["list", "search"])
def test_pagination_is_rejected_consistently_before_database(kwargs, operation):
    service = CustomerService(NoDatabase())
    arguments = ("user",) if operation == "search" else ()
    with pytest.raises(ValidationError):
        getattr(service, operation)(*arguments, **kwargs)


def test_search_rejects_invalid_active_filter_before_database():
    with pytest.raises(ValidationError):
        CustomerService(NoDatabase()).search("user", active="yes")


@pytest.mark.parametrize(
    "operation",
    [
        "create",
        "update",
        "find_by_email",
        "create_with_profile",
        "update_with_profile",
    ],
)
def test_overlong_normalized_email_is_rejected_before_database(operation):
    service = CustomerService(NoDatabase())
    email = "İ" * 148 + "@example.com"
    actions = {
        "create": lambda: service.create("user", email),
        "update": lambda: service.update(1, "user", email),
        "find_by_email": lambda: service.find_by_email(email),
        "create_with_profile": lambda: service.create_with_profile(
            "user", email, profile=ProfileData()
        ),
        "update_with_profile": lambda: service.update_with_profile(
            1, "user", email, profile=ProfileData()
        ),
    }
    with pytest.raises(ValidationError, match="160"):
        actions[operation]()


def test_mutations_validate_before_database():
    customers = CustomerService(NoDatabase())
    profiles = ProfileService(NoDatabase())
    with pytest.raises(ValidationError):
        customers.create_with_profile("user", "u@example.com", profile=ProfileData(about=123))
    with pytest.raises(ValidationError):
        customers.update(1, "", "u@example.com")
    with pytest.raises(ValidationError):
        customers.set_active(1, 1)
    with pytest.raises(ValidationError):
        profiles.create(1, ProfileData(full_name="n" * 121))


def test_create_customer_and_profile_share_transaction(monkeypatch, transaction_db):
    database, connection = transaction_db
    service = CustomerService(database)
    customer = Mock(id=7)
    customers, profiles = Mock(), Mock()
    customers.create.return_value = customer
    service.repository_type = Mock(return_value=customers)
    profile_factory = Mock(return_value=profiles)
    monkeypatch.setattr(customer_module, "ProfileRepository", profile_factory)

    detail = service.create_with_profile(
        " customer ", " USER@example.COM ", profile=ProfileData(full_name=" Full Name ")
    )
    database.transaction.assert_called_once_with(Permission.CUSTOMER_WRITE)
    service.repository_type.assert_called_once_with(connection)
    profile_factory.assert_called_once_with(connection)
    customers.create.assert_called_once_with("customer", "user@example.com", None)
    profiles.create.assert_called_once_with(7, ProfileData(full_name="Full Name"))
    assert detail.customer is customer
    assert detail.profile is profiles.create.return_value


@pytest.mark.parametrize("profile_exists", [False, True])
def test_update_customer_creates_profile_only_when_missing(
    monkeypatch,
    transaction_db,
    profile_exists,
):
    database, connection = transaction_db
    customer, saved_profile = Mock(id=7), Mock()
    customers, profiles = Mock(), Mock()
    customers.update.return_value = customer
    profiles.update.return_value = saved_profile if profile_exists else None
    profiles.create.return_value = saved_profile
    service = CustomerService(database)
    service.repository_type = Mock(return_value=customers)
    factory = Mock(return_value=profiles)
    monkeypatch.setattr(customer_module, "ProfileRepository", factory)
    data = ProfileData(full_name="Full Name")

    detail = service.update_with_profile(7, "customer", "user@example.com", profile=data)
    database.transaction.assert_called_once_with(Permission.CUSTOMER_WRITE)
    factory.assert_called_once_with(connection)
    profiles.update.assert_called_once_with(7, data)
    if profile_exists:
        profiles.create.assert_not_called()
    else:
        profiles.create.assert_called_once_with(7, data)
    assert detail.customer is customer
    assert detail.profile is saved_profile


def test_delete_profile_preserves_customer(monkeypatch, transaction_db):
    database, connection = transaction_db
    customers, profiles = Mock(), Mock()
    monkeypatch.setattr(customer_module, "CustomerRepository", Mock(return_value=customers))
    profile_factory = Mock(return_value=profiles)
    monkeypatch.setattr(customer_module, "ProfileRepository", profile_factory)

    assert ProfileService(database).delete(7) is profiles.delete_for_customer.return_value
    database.transaction.assert_called_once_with(Permission.CUSTOMER_ADMIN)
    customers.lock.assert_called_once_with(7)
    profile_factory.assert_called_once_with(connection)
    profiles.delete_for_customer.assert_called_once_with(7)
    customers.delete.assert_not_called()
