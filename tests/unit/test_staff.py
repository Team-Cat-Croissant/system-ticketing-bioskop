from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import Mock, call

import pytest

from cinema_ticketing.core.access import Permission, StaffRole, allows
from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ValidationError,
)
from cinema_ticketing.database.connection import Database, require_permission
from cinema_ticketing.modules import staff
from cinema_ticketing.modules.staff import StaffService

PASSWORD = "test-staff-password"


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (
            StaffRole.CASHIER,
            {
                Permission.CUSTOMER_READ,
                Permission.CUSTOMER_WRITE,
                Permission.CATALOG_READ,
                Permission.BOOKING_READ,
                Permission.BOOKING_WRITE,
                Permission.PAYMENT,
            },
        ),
        (
            StaffRole.OPERATIONS_ADMIN,
            {
                Permission.CUSTOMER_READ,
                Permission.CUSTOMER_ADMIN,
                Permission.CATALOG_READ,
                Permission.CATALOG_WRITE,
                Permission.BOOKING_READ,
                Permission.BOOKING_EXPIRE,
            },
        ),
        (StaffRole.MANAGER, {Permission.REPORT_READ}),
    ],
)
def test_staff_role_permissions(role, expected):
    assert {permission for permission in Permission if allows(role, permission)} == expected


def test_authentication_starts_session_and_logout_revokes_it(transaction_db, monkeypatch):
    database, connection = transaction_db
    service = StaffService(database)
    expires_at = datetime.now(UTC) + timedelta(hours=8)
    stored_hash = staff._PASSWORDS.hash(PASSWORD)
    connection.execute.return_value.fetchone.side_effect = [
        (7, stored_hash, "cashier", True, 2, None, None),
        (expires_at,),
    ]
    token = "known-test-token"
    monkeypatch.setattr(staff, "token_urlsafe", lambda length: token)

    session = service.authenticate("  KASIR ", PASSWORD)
    assert (session.username, session.role, session.expires_at) == (
        "kasir",
        StaffRole.CASHIER,
        expires_at,
    )
    assert session.token == token
    assert token not in repr(session)
    expected_hash = sha256(token.encode()).hexdigest()
    calls = connection.execute.call_args_list
    assert [item.args[1] for item in calls] == [("kasir",), (7,), (7,), (expected_hash, 7)]
    assert "failed_attempts = 0" in calls[1].args[0]
    assert "INSERT INTO staff_sessions" in calls[3].args[0]

    service.logout(session)
    connection.execute.assert_called_with(
        "DELETE FROM staff_sessions WHERE token_hash = %s", (expected_hash,)
    )


@pytest.mark.parametrize(
    ("attempts", "previous_lock", "expected"),
    [
        (1, None, (2, False, 7)),
        (4, None, (5, True, 7)),
        (5, datetime(2026, 1, 1, tzinfo=UTC), (1, False, 7)),
    ],
)
def test_invalid_password_records_attempt_and_locks_at_limit(
    transaction_db,
    attempts,
    previous_lock,
    expected,
):
    database, connection = transaction_db
    stored_hash = staff._PASSWORDS.hash(PASSWORD)
    connection.execute.return_value.fetchone.return_value = (
        7,
        stored_hash,
        "cashier",
        True,
        attempts,
        previous_lock,
        False,
    )
    with pytest.raises(AuthenticationError):
        StaffService(database).authenticate("kasir", "wrong-password")

    assert connection.execute.call_count == 2
    assert connection.execute.call_args.args[1] == expected
    database.transaction.return_value.__exit__.assert_called_once_with(None, None, None)


@pytest.mark.parametrize(
    "row",
    [None, (7, None, "cashier", False, 0, None, False), (7, None, "cashier", True, 5, None, True)],
)
def test_unavailable_account_cannot_start_a_session(transaction_db, row):
    database, connection = transaction_db
    connection.execute.return_value.fetchone.return_value = row
    with pytest.raises(AuthenticationError, match="Username atau password salah"):
        StaffService(database).authenticate("kasir", PASSWORD)
    connection.execute.assert_called_once()


@pytest.mark.parametrize(
    ("row", "error"), [(None, AuthenticationError), ((7, "manager"), AuthorizationError)]
)
def test_permission_denial_does_not_set_actor(row, error):
    connection = Mock()
    connection.execute.return_value.fetchone.return_value = row
    with pytest.raises(error):
        require_permission(connection, Permission.PAYMENT)
    connection.execute.assert_called_once()


def test_database_applies_session_and_actor_before_yield(monkeypatch, transaction_db):
    database, connection = transaction_db
    connect = Mock(return_value=database.transaction.return_value)
    monkeypatch.setattr("cinema_ticketing.database.connection.psycopg.connect", connect)
    connection.transaction.return_value = database.transaction.return_value
    connection.execute.return_value.fetchone.return_value = (7, "cashier")
    db = Database(Settings("postgresql://localhost/test"))

    with pytest.raises(AuthenticationError), db.transaction(Permission.PAYMENT):
        pytest.fail("Transaksi tanpa sesi harus ditolak.")
    connect.assert_not_called()

    token = "known-test-token"
    with db.with_session(token).transaction(Permission.PAYMENT) as in_use:
        assert in_use is connection
        assert connection.execute.call_args_list[1] == call(
            "SELECT set_config('cinema.staff_session', %s, true)",
            (sha256(token.encode()).hexdigest(),),
        )
        connection.execute.assert_called_with(
            "SELECT set_config('cinema.staff_actor', %s, true)", ("7",)
        )


def test_provision_normalizes_username_and_stores_hash(transaction_db):
    database, connection = transaction_db
    connection.execute.return_value.fetchone.return_value = (True,)
    service = StaffService(database)
    with pytest.raises(ValidationError, match="Password"):
        service.provision("kasir", "too-short", StaffRole.CASHIER)
    database.transaction.assert_not_called()

    service.provision("  KASIR ", PASSWORD, StaffRole.CASHIER)
    username, password_hash, role = connection.execute.call_args.args[1]
    assert (username, role) == ("kasir", "cashier")
    assert password_hash != PASSWORD
    assert staff._PASSWORDS.verify(password_hash, PASSWORD)


def test_deactivate_revokes_staff_sessions(transaction_db):
    database, connection = transaction_db
    connection.execute.return_value.fetchone.side_effect = [(True,), (7,)]
    StaffService(database).deactivate(" KASIR ")
    assert connection.execute.call_args_list[1].args[1] == ("kasir",)
    connection.execute.assert_called_with("DELETE FROM staff_sessions WHERE staff_id = %s", (7,))
