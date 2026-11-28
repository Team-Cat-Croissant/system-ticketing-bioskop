"""Parser dan penanganan error CLI tanpa mengakses PostgreSQL."""

from decimal import Decimal
from unittest.mock import Mock

import pytest
from psycopg import OperationalError

from cinema_ticketing import main as cli
from cinema_ticketing.cli import commands
from cinema_ticketing.cli.output import print_json
from cinema_ticketing.core.exceptions import AuthenticationError, ConfigurationError, ConflictError


@pytest.fixture
def forbid_configuration(monkeypatch):
    def fail():
        raise AssertionError("Help dan argumen tidak valid tidak boleh mengakses konfigurasi.")

    monkeypatch.setattr(cli.Settings, "from_env", fail)


def test_no_arguments_prints_help_without_database(forbid_configuration, capsys):
    assert cli.main([]) == 0
    output = capsys.readouterr()
    for module_name in (
        "customer",
        "profile",
        "cinema",
        "studio",
        "seat",
        "movie",
        "showtime",
        "booking",
        "ticket",
        "payment",
        "report",
    ):
        assert module_name in output.out
    assert output.err == ""


@pytest.mark.parametrize(
    "arguments",
    [
        ["--help"],
        ["customer", "--help"],
        ["profile", "--help"],
        ["cinema", "--help"],
        ["studio", "--help"],
        ["seat", "--help"],
        ["movie", "--help"],
        ["showtime", "--help"],
        ["booking", "--help"],
        ["ticket", "--help"],
        ["payment", "--help"],
        ["report", "--help"],
        ["booking", "create", "--help"],
        ["booking", "expire-stale", "--help"],
        ["ticket", "list-by-showtime", "--help"],
        ["payment", "process", "--help"],
        ["payment", "history", "--help"],
        ["report", "revenue", "--help"],
        ["report", "payment-success", "--help"],
        ["customer", "create-with-profile", "--help"],
        ["profile", "update", "--help"],
        ["cinema", "create", "--help"],
        ["studio", "layout", "--help"],
        ["seat", "generate", "--help"],
        ["movie", "create", "--help"],
        ["showtime", "availability", "--help"],
    ],
)
def test_help_needs_no_database(forbid_configuration, capsys, arguments):
    with pytest.raises(SystemExit) as exc:
        cli.main(arguments)
    assert exc.value.code == 0
    assert "usage:" in capsys.readouterr().out


@pytest.mark.parametrize(
    "arguments",
    [
        ["customer"],
        ["profile"],
        ["cinema"],
        ["studio"],
        ["seat"],
        ["movie"],
        ["showtime"],
        ["booking"],
        ["ticket"],
        ["booking", "create"],
        ["booking", "get", "--booking-id", "0"],
        ["booking", "cancel", "--booking-id", "-1"],
        ["booking", "expire", "--booking-id", str(2**63)],
        ["booking", "detail", "--booking-id", "abc"],
        ["booking", "find-code", "--booking-code", "AB"],
        ["booking", "find-code", "--booking-code", "BAD@CODE"],
        ["booking", "list", "--customer-id", "0"],
        ["booking", "list", "--offset", "-1"],
        ["booking", "expire-stale", "--limit", "0"],
        ["booking", "expire-stale", "--limit", "1001"],
        ["booking", "expire-stale", "--offset", "1"],
        ["booking", "validate-payable"],
        ["booking", "confirm-payment", "--booking-id", "1"],
        ["ticket", "get", "--ticket-id", "0"],
        ["ticket", "get", "--ticket-id", str(2**63)],
        ["ticket", "list", "--limit", "1001"],
        ["ticket", "list-by-booking"],
        ["ticket", "list-by-showtime", "--showtime-id", "-1"],
        ["payment"],
        ["payment", "get", "--payment-id", "0"],
        ["payment", "history"],
        ["payment", "process", "--booking-id", "1"],
        ["payment", "process", "--booking-id", "1", "--amount", "0", "--method", "CARD"],
        [
            "payment",
            "process",
            "--booking-id",
            "1",
            "--amount",
            "1000.001",
            "--method",
            "CARD",
        ],
        [
            "payment",
            "process",
            "--booking-id",
            "1",
            "--amount",
            "10000",
            "--method",
            "CARD PAY",
        ],
        [
            "payment",
            "process",
            "--booking-id",
            "1",
            "--amount",
            "10000",
            "--method",
            "CARD",
            "--reference",
            "REF 1",
        ],
        [
            "payment",
            "process",
            "--booking-id",
            "1",
            "--amount",
            "10000",
            "--method",
            "CARD",
            "--result",
            "maybe",
        ],
        [
            "payment",
            "process",
            "--booking-id",
            "1",
            "--amount",
            "10000",
            "--method",
            "CARD",
            "--paid-at",
            "invalid",
        ],
        ["report"],
        ["report", "revenue"],
        ["report", "revenue", "--from", "invalid", "--to", "2026-12-01T10:00:00Z"],
        [
            "report",
            "revenue",
            "--from",
            "2026-12-01T10:00:00",
            "--to",
            "2026-12-02T10:00:00Z",
        ],
        ["unknown"],
        ["customer", "create", "--username", "user"],
        ["customer", "get", "--customer-id", "0"],
        ["profile", "get", "--customer-id", "-1"],
        ["customer", "get", "--customer-id", "1.5"],
        ["customer", "get", "--customer-id", str(2**63)],
        ["customer", "list", "--limit", "0"],
        ["customer", "list", "--limit", "1001"],
        ["customer", "list", "--offset", "-1"],
        ["customer", "list", "--offset", "abc"],
        ["customer", "list", "--offset", str(2**63)],
        ["customer", "search", "--query", "user", "--active", "maybe"],
        ["customer", "set-active", "--customer-id", "1"],
        ["customer", "delete", "--customer-id", "1", "--username", "unused"],
        ["--check-db", "customer", "list"],
        ["cinema", "get", "--cinema-id", "0"],
        ["studio", "create", "--cinema-id", "1"],
        ["seat", "create", "--studio-id", "1", "--seat-row", "A"],
        ["movie", "create", "--title", "Film", "--duration-minutes", "0"],
        ["movie", "create", "--title", "Film", "--duration-minutes", "-10"],
        [
            "showtime",
            "create",
            "--movie-id",
            "1",
            "--studio-id",
            "1",
            "--starts-at",
            "invalid",
            "--base-price",
            "50000",
        ],
        [
            "showtime",
            "create",
            "--movie-id",
            "1",
            "--studio-id",
            "1",
            "--starts-at",
            "2026-12-01T10:00:00Z",
            "--base-price",
            "-100",
        ],
    ],
)
def test_invalid_arguments_rejected_before_configuration(forbid_configuration, capsys, arguments):
    with pytest.raises(SystemExit) as exc:
        cli.main(arguments)
    assert exc.value.code == 2
    assert "error:" in capsys.readouterr().err


@pytest.mark.parametrize(
    "extra",
    [
        [],
        ["--seat-ids"],
        ["--seat-ids", "0"],
        ["--seat-ids", "1.5"],
        ["--seat-ids", str(2**63)],
        ["--seat-ids", "1", "--expires-in-minutes", "0"],
        ["--seat-ids", "1", "--expires-in-minutes", "61"],
        ["--seat-ids", "1", "--booking-code", "INVALID@CODE"],
    ],
)
def test_invalid_booking_selection_needs_no_database(forbid_configuration, capsys, extra):
    with pytest.raises(SystemExit) as exc:
        cli.main(["booking", "create", "--customer-id", "1", "--showtime-id", "1", *extra])
    assert exc.value.code == 2
    assert "error:" in capsys.readouterr().err


def test_configuration_error_is_reported_without_traceback(monkeypatch, capsys):
    def fail():
        raise ConfigurationError("DATABASE_URL belum diatur.")

    monkeypatch.setattr(cli.Settings, "from_env", fail)
    assert cli.main(["customer", "list"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "DATABASE_URL belum diatur.\n"


def test_database_error_does_not_print_connection_secrets(monkeypatch, capsys):
    class FailedDatabase:
        def __init__(self, settings):
            pass

        def check_connection(self):
            raise OperationalError("sensitive database diagnostics")

    monkeypatch.setattr(cli.Settings, "from_env", lambda: object())
    monkeypatch.setattr(cli, "Database", FailedDatabase)
    assert cli.main(["--check-db"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "PostgreSQL gagal" in output.err
    assert "sensitive" not in output.err


def test_print_json_serializes_decimal(capsys):
    data = {"price": Decimal("50000.00"), "active": True}
    print_json(data)
    out = capsys.readouterr().out
    assert '"50000.00"' in out


@pytest.fixture
def staff_cli(monkeypatch):
    database, staff_service = Mock(), Mock()
    monkeypatch.setattr(cli.Settings, "from_env", Mock())
    monkeypatch.setattr(cli, "Database", Mock(return_value=database))
    monkeypatch.setattr(cli, "StaffService", Mock(return_value=staff_service))
    monkeypatch.setattr(cli, "getpass", Mock(return_value="test-password"))
    staff_service.authenticate.return_value = Mock(token="test-token")
    return database, staff_service


@pytest.mark.parametrize(
    ("selection", "customer_id"), [(["--walk-in"], None), (["--customer-id", "3"], 3)]
)
def test_cli_authenticates_staff_and_dispatches_reservation(
    monkeypatch, staff_cli, capsys, selection, customer_id
):
    database, staff_service = staff_cli
    booking_service = Mock()
    booking_service.create_reservation.return_value = {"booking_id": 8}
    factory = Mock(return_value=booking_service)
    monkeypatch.setattr(commands, "BookingService", factory)
    assert (
        cli.main(
            [
                "--staff",
                "kasir",
                "booking",
                "create",
                "--showtime-id",
                "5",
                "--seat-ids",
                "10",
                *selection,
            ]
        )
        == 0
    )

    staff_service.authenticate.assert_called_once_with("kasir", "test-password")
    database.with_session.assert_called_once_with("test-token")
    factory.assert_called_once_with(database.with_session.return_value)
    args = booking_service.create_reservation.call_args.args
    assert args == (customer_id, 5, [10])
    staff_service.logout.assert_called_once_with(staff_service.authenticate.return_value)
    assert '"booking_id": 8' in capsys.readouterr().out


def test_cli_login_error_does_not_dispatch(monkeypatch, staff_cli, capsys):
    database, staff_service = staff_cli
    staff_service.authenticate.side_effect = AuthenticationError("Login ditolak.")
    factory = Mock()
    monkeypatch.setattr(commands, "BookingService", factory)
    assert cli.main(["--staff", "kasir", "booking", "list"]) == 1
    assert capsys.readouterr().err == "Login ditolak.\n"
    database.with_session.assert_not_called()
    factory.assert_not_called()


def test_cli_logs_out_when_service_rejects_operation(monkeypatch, staff_cli, capsys):
    _, staff_service = staff_cli
    booking_service = Mock()
    booking_service.list.side_effect = ConflictError("Data tidak tersedia.")
    monkeypatch.setattr(commands, "BookingService", Mock(return_value=booking_service))
    assert cli.main(["--staff", "kasir", "booking", "list"]) == 1
    staff_service.logout.assert_called_once_with(staff_service.authenticate.return_value)
    assert capsys.readouterr().err == "Data tidak tersedia.\n"
