"""Parser dan penanganan error CLI tanpa mengakses PostgreSQL."""

import pytest
from psycopg import OperationalError

from cinema_ticketing import main as cli
from cinema_ticketing.core.exceptions import ConfigurationError


@pytest.fixture
def forbid_configuration(monkeypatch):
    def fail():
        raise AssertionError("Help dan argumen tidak valid tidak boleh mengakses konfigurasi.")

    monkeypatch.setattr(cli.Settings, "from_env", fail)


def test_no_arguments_prints_help_without_database(forbid_configuration, capsys):
    assert cli.main([]) == 0
    output = capsys.readouterr()
    assert "customer" in output.out and "profile" in output.out
    assert output.err == ""


@pytest.mark.parametrize(
    "arguments",
    [
        ["--help"],
        ["customer", "--help"],
        ["profile", "--help"],
        ["customer", "create-with-profile", "--help"],
        ["profile", "update", "--help"],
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
    ],
)
def test_invalid_arguments_rejected_before_configuration(forbid_configuration, capsys, arguments):
    with pytest.raises(SystemExit) as exc:
        cli.main(arguments)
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
