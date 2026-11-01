import json
from uuid import uuid4

import pytest

from cinema_ticketing import main as cli
from cinema_ticketing.core.config import Settings

pytestmark = pytest.mark.integration


@pytest.fixture
def run_cli(database, monkeypatch, capsys):
    monkeypatch.setattr(
        cli.Settings, "from_env", lambda: Settings(database_url="postgresql:///cli_test")
    )
    monkeypatch.setattr(cli, "Database", lambda settings: database)

    def run(arguments, *, status=0):
        assert cli.main(arguments) == status
        output = capsys.readouterr()
        if status:
            assert output.out == ""
            assert output.err
            assert "Traceback" not in output.err
            return output.err
        assert output.err == ""
        return json.loads(output.out)

    return run


@pytest.fixture
def cli_customer(run_cli):
    token = uuid4().hex
    return run_cli(["customer", "create", "--username", token, "--email", f"{token}@example.com"])


@pytest.fixture
def cli_customer_with_profile(run_cli):
    token = uuid4().hex
    return run_cli(
        [
            "customer",
            "create-with-profile",
            "--username",
            token,
            "--email",
            f"{token}@example.com",
            "--phone",
            "+62 (812) 3456-7890",
            "--full-name",
            " Yusep ",
            "--description",
            "PBO",
            "--about",
            "Mahasiswa",
        ]
    )


def test_cli_combined_create_and_detail(run_cli, cli_customer_with_profile):
    detail = cli_customer_with_profile
    customer = detail["customer"]
    assert customer["phone"] == "+6281234567890"
    assert detail["profile"]["full_name"] == "Yusep"
    assert "T" in customer["created_at"]
    assert run_cli(["customer", "detail", "--customer-id", str(customer["customer_id"])]) == detail


def test_cli_customer_reads_and_search(run_cli, cli_customer):
    customer = cli_customer
    customer_id = str(customer["customer_id"])
    assert run_cli(["customer", "get", "--customer-id", customer_id]) == customer
    assert run_cli(["customer", "detail", "--customer-id", customer_id])["profile"] is None
    assert customer in run_cli(["customer", "list", "--limit", "1000", "--offset", "0"])
    assert run_cli(["customer", "find-email", "--email", customer["email"].upper()]) == customer
    assert run_cli(["customer", "search", "--query", customer["username"], "--active", "true"]) == [
        customer
    ]
    assert run_cli(["customer", "search", "--query", customer["username"]]) == [customer]


def test_cli_customer_activation_and_filters(run_cli, cli_customer):
    customer_id = str(cli_customer["customer_id"])
    query = cli_customer["username"]
    inactive = run_cli(["customer", "deactivate", "--customer-id", customer_id])
    assert inactive["is_active"] is False
    assert run_cli(["customer", "search", "--query", query, "--active", "true"]) == []
    assert run_cli(["customer", "search", "--query", query, "--active", "false"]) == [inactive]
    assert run_cli(["customer", "activate", "--customer-id", customer_id])["is_active"] is True
    assert (
        run_cli(["customer", "set-active", "--customer-id", customer_id, "--active", "false"])[
            "is_active"
        ]
        is False
    )


def test_cli_combined_update_preserves_active_status(run_cli, cli_customer_with_profile):
    customer = cli_customer_with_profile["customer"]
    customer_id = str(customer["customer_id"])
    run_cli(["customer", "deactivate", "--customer-id", customer_id])
    changed = run_cli(
        [
            "customer",
            "update-with-profile",
            "--customer-id",
            customer_id,
            "--username",
            customer["username"],
            "--email",
            customer["email"],
            "--full-name",
            "Nama baru",
        ]
    )
    assert changed["profile"]["full_name"] == "Nama baru"
    assert changed["customer"]["phone"] is None
    assert changed["customer"]["is_active"] is False
    assert run_cli(["profile", "get", "--customer-id", customer_id]) == changed["profile"]


def test_cli_profile_create(run_cli, cli_customer):
    customer_id = str(cli_customer["customer_id"])
    profile = run_cli(["profile", "create", "--customer-id", customer_id, "--full-name", "Yusep"])
    assert profile["customer_id"] == cli_customer["customer_id"]
    assert profile["full_name"] == "Yusep"
    assert run_cli(["profile", "get", "--customer-id", customer_id]) == profile


def test_cli_profile_update_clears_omitted_fields(run_cli, cli_customer_with_profile):
    customer_id = str(cli_customer_with_profile["customer"]["customer_id"])
    updated = run_cli(["profile", "update", "--customer-id", customer_id, "--about", " Baru "])
    assert updated["about"] == "Baru"
    assert updated["full_name"] is None
    assert updated["description"] is None
    assert run_cli(["profile", "get", "--customer-id", customer_id]) == updated


def test_cli_duplicate_profile_keeps_original(run_cli, cli_customer_with_profile):
    customer_id = str(cli_customer_with_profile["customer"]["customer_id"])
    error = run_cli(["profile", "create", "--customer-id", customer_id], status=1)
    assert "profil" in error
    assert (
        run_cli(["profile", "get", "--customer-id", customer_id])
        == cli_customer_with_profile["profile"]
    )


def test_cli_profile_delete_keeps_customer(run_cli, cli_customer_with_profile):
    customer = cli_customer_with_profile["customer"]
    customer_id = str(customer["customer_id"])
    run_cli(["profile", "delete", "--customer-id", customer_id])
    run_cli(["profile", "get", "--customer-id", customer_id], status=1)
    assert run_cli(["customer", "get", "--customer-id", customer_id]) == customer


def test_cli_customer_delete_also_removes_profile(run_cli, cli_customer_with_profile):
    customer = cli_customer_with_profile["customer"]
    customer_id = str(customer["customer_id"])
    run_cli(["customer", "delete", "--customer-id", customer_id])
    run_cli(["customer", "get", "--customer-id", customer_id], status=1)
    run_cli(["profile", "get", "--customer-id", customer_id], status=1)
    assert run_cli(["customer", "find-email", "--email", customer["email"]]) is None


def test_cli_customer_update(run_cli, cli_customer):
    customer = cli_customer
    updated = run_cli(
        [
            "customer",
            "update",
            "--customer-id",
            str(customer["customer_id"]),
            "--username",
            customer["username"] + "new",
            "--email",
            customer["email"],
            "--phone",
            "+6281234567890",
        ]
    )
    assert updated["username"] == customer["username"] + "new"
    assert updated["phone"] == "+6281234567890"


def test_cli_invalid_customer_update_keeps_original(run_cli, cli_customer):
    customer = cli_customer
    customer_id = str(customer["customer_id"])
    run_cli(
        [
            "customer",
            "update",
            "--customer-id",
            customer_id,
            "--username",
            customer["username"] + "new",
            "--email",
            customer["email"],
            "--phone",
            "123",
        ],
        status=1,
    )
    assert run_cli(["customer", "get", "--customer-id", customer_id]) == customer


def test_cli_check_db(database, monkeypatch, capsys):
    monkeypatch.setattr(
        cli.Settings, "from_env", lambda: Settings(database_url="postgresql:///cli_test")
    )
    monkeypatch.setattr(cli, "Database", lambda settings: database)
    assert cli.main(["--check-db"]) == 0
    assert capsys.readouterr().out == "Koneksi PostgreSQL berhasil.\n"
