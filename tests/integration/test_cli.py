import json
from datetime import UTC, datetime, timedelta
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


@pytest.fixture
def cli_reservation_env(run_cli, cli_customer):
    cinema = run_cli(["cinema", "create", "--name", "CLI Cinema", "--address", "Jl. Uji"])
    studio = run_cli(
        [
            "studio",
            "create",
            "--cinema-id",
            str(cinema["cinema_id"]),
            "--studio-name",
            "CLI Studio",
        ]
    )
    seats = [
        run_cli(
            [
                "seat",
                "create",
                "--studio-id",
                str(studio["studio_id"]),
                "--seat-row",
                "A",
                "--seat-number",
                str(number),
            ]
        )
        for number in range(1, 4)
    ]
    movie = run_cli(["movie", "create", "--title", "CLI Movie", "--duration-minutes", "120"])
    showtime = run_cli(
        [
            "showtime",
            "create",
            "--movie-id",
            str(movie["movie_id"]),
            "--studio-id",
            str(studio["studio_id"]),
            "--starts-at",
            (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "--base-price",
            "50000",
        ]
    )
    return {
        "customer_id": str(cli_customer["customer_id"]),
        "showtime_id": str(showtime["showtime_id"]),
        "seat_ids": [str(seat["seat_id"]) for seat in seats],
    }


def reserve_cli(run_cli, env, *, seats=None, extra=(), status=0):
    return run_cli(
        [
            "booking",
            "create",
            "--customer-id",
            env["customer_id"],
            "--showtime-id",
            env["showtime_id"],
            "--seat-ids",
            *(env["seat_ids"][:2] if seats is None else seats),
            *extra,
        ],
        status=status,
    )


def test_cli_booking_and_ticket_reads(run_cli, cli_reservation_env):
    env = cli_reservation_env
    before = datetime.now(UTC)
    detail = reserve_cli(run_cli, env)
    booking = detail["booking"]
    booking_id = str(booking["booking_id"])
    assert booking["status"] == "PENDING"
    assert booking["total_amount"] == "100000.00"
    assert (
        14 * 60 < (datetime.fromisoformat(booking["expires_at"]) - before).total_seconds() < 16 * 60
    )
    assert len(detail["tickets"]) == 2
    assert {ticket["status"] for ticket in detail["tickets"]} == {"RESERVED"}
    assert run_cli(["booking", "get", "--booking-id", booking_id]) == booking
    assert run_cli(["booking", "detail", "--booking-id", booking_id]) == detail
    assert (
        run_cli(
            [
                "booking",
                "find-code",
                "--booking-code",
                booking["booking_code"].lower(),
            ]
        )
        == detail
    )
    assert run_cli(["booking", "validate-payable", "--booking-id", booking_id]) == booking
    assert run_cli(["booking", "list", "--customer-id", env["customer_id"]]) == [booking]
    assert (
        run_cli(
            [
                "booking",
                "list",
                "--customer-id",
                env["customer_id"],
                "--offset",
                "1",
            ]
        )
        == []
    )
    assert booking in run_cli(["booking", "list", "--limit", "1000"])
    assert run_cli(["ticket", "list-by-booking", "--booking-id", booking_id]) == detail["tickets"]
    assert (
        run_cli(
            [
                "ticket",
                "list-by-showtime",
                "--showtime-id",
                env["showtime_id"],
            ]
        )
        == detail["tickets"]
    )
    tickets = run_cli(["ticket", "list", "--limit", "1000"])
    for ticket in detail["tickets"]:
        assert run_cli(["ticket", "get", "--ticket-id", str(ticket["ticket_id"])]) == ticket
        assert ticket in tickets


def test_cli_cancel_releases_seats_and_is_idempotent(run_cli, cli_reservation_env):
    detail = reserve_cli(run_cli, cli_reservation_env)
    args = ["booking", "cancel", "--booking-id", str(detail["booking"]["booking_id"])]
    cancelled = run_cli(args)
    assert cancelled["booking"]["status"] == "CANCELLED"
    assert {ticket["status"] for ticket in cancelled["tickets"]} == {"CANCELLED"}
    assert run_cli(args) == cancelled
    assert reserve_cli(run_cli, cli_reservation_env)["booking"]["status"] == "PENDING"


def test_cli_booking_conflict_rolls_back_multi_seat_reservation(run_cli, cli_reservation_env):
    env = cli_reservation_env
    original = reserve_cli(run_cli, env)
    assert "dipesan" in reserve_cli(run_cli, env, seats=env["seat_ids"][1:], status=1)
    assert run_cli(["booking", "list", "--customer-id", env["customer_id"]]) == [
        original["booking"]
    ]
    # Kursi ketiga dari percobaan yang gagal tetap tersedia.
    assert len(reserve_cli(run_cli, env, seats=env["seat_ids"][2:])["tickets"]) == 1


@pytest.mark.parametrize("selection", ["duplicate", "quota"])
def test_cli_booking_rejects_invalid_seat_selection(run_cli, cli_reservation_env, selection):
    seats = (
        cli_reservation_env["seat_ids"][:1] * 2
        if selection == "duplicate"
        else [str(number) for number in range(1, 12)]
    )
    error = reserve_cli(run_cli, cli_reservation_env, seats=seats, status=1)
    assert ("duplikat" if selection == "duplicate" else "Maksimal") in error
    assert (
        run_cli(
            [
                "booking",
                "list",
                "--customer-id",
                cli_reservation_env["customer_id"],
            ]
        )
        == []
    )


@pytest.mark.parametrize("batch", [False, True])
def test_cli_booking_expiry_uses_actual_deadline(database, run_cli, cli_reservation_env, batch):
    detail = reserve_cli(run_cli, cli_reservation_env, extra=["--expires-in-minutes", "30"])
    booking = detail["booking"]
    booking_id = str(booking["booking_id"])
    assert "kedaluwarsa" in run_cli(["booking", "expire", "--booking-id", booking_id], status=1)
    with database.transaction() as connection:
        connection.execute(
            "UPDATE bookings SET expires_at = NOW() - INTERVAL '1 minute' WHERE booking_id = %s",
            (booking["booking_id"],),
        )
    run_cli(["booking", "validate-payable", "--booking-id", booking_id], status=1)
    if batch:
        result = run_cli(["booking", "expire-stale", "--limit", "1000"])
        assert result["expired_count"] >= 1
    else:
        run_cli(["booking", "expire", "--booking-id", booking_id])
    expired = run_cli(["booking", "detail", "--booking-id", booking_id])
    assert expired["booking"]["status"] == "EXPIRED"
    assert {ticket["status"] for ticket in expired["tickets"]} == {"EXPIRED"}
    assert run_cli(["booking", "expire", "--booking-id", booking_id]) == expired
    assert reserve_cli(run_cli, cli_reservation_env)["booking"]["status"] == "PENDING"


def test_cli_booking_custom_code_and_duplicate_rollback(run_cli, cli_reservation_env):
    code = "CLI-" + uuid4().hex[:16]
    detail = reserve_cli(run_cli, cli_reservation_env, extra=["--booking-code", code])
    assert detail["booking"]["booking_code"] == code.upper()
    assert "digunakan" in reserve_cli(
        run_cli,
        cli_reservation_env,
        seats=cli_reservation_env["seat_ids"][2:],
        extra=["--booking-code", code],
        status=1,
    )
    assert (
        len(
            run_cli(
                [
                    "booking",
                    "list",
                    "--customer-id",
                    cli_reservation_env["customer_id"],
                ]
            )
        )
        == 1
    )


@pytest.mark.parametrize(
    "arguments",
    [
        ["booking", "get", "--booking-id", str(2**63 - 1)],
        ["booking", "detail", "--booking-id", str(2**63 - 1)],
        ["booking", "cancel", "--booking-id", str(2**63 - 1)],
        ["booking", "find-code", "--booking-code", "MISSING-" + uuid4().hex[:16]],
        ["ticket", "get", "--ticket-id", str(2**63 - 1)],
    ],
)
def test_cli_missing_booking_and_ticket_errors(run_cli, arguments):
    assert "tidak ditemukan" in run_cli(arguments, status=1)


def payment_args(booking_id, amount="100000", result="success"):
    return [
        "payment",
        "process",
        "--booking-id",
        booking_id,
        "--amount",
        amount,
        "--method",
        "card",
        "--result",
        result,
    ]


def test_cli_payment_success_and_reports(run_cli, cli_reservation_env):
    detail = reserve_cli(run_cli, cli_reservation_env)
    booking_id = str(detail["booking"]["booking_id"])

    result = run_cli(payment_args(booking_id))
    payment = result["payment"]
    assert payment["status"] == "SUCCESS"
    assert payment["payment_method"] == "CARD"
    assert payment["amount"] == "100000.00"
    assert payment["paid_at"] is not None
    assert result["booking"]["status"] == "PAID"
    assert {ticket["status"] for ticket in result["tickets"]} == {"ISSUED"}

    payment_id = str(payment["payment_id"])
    assert run_cli(["payment", "get", "--payment-id", payment_id]) == payment
    assert run_cli(["payment", "history", "--booking-id", booking_id]) == [payment]
    assert payment in run_cli(["payment", "list", "--limit", "1000"])

    now = datetime.now(UTC)
    report_range = [
        "--from",
        (now - timedelta(hours=1)).isoformat(),
        "--to",
        (now + timedelta(days=3)).isoformat(),
    ]
    revenue = run_cli(["report", "revenue", *report_range])
    assert len(revenue) == 1
    assert revenue[0]["revenue"] == "100000.00"
    assert revenue[0]["payment_count"] == 1

    tickets = run_cli(["report", "tickets", *report_range])
    assert tickets[0]["paid_tickets"] == 2
    assert tickets[0]["revenue"] == "100000.00"

    occupancy = run_cli(["report", "occupancy", *report_range])
    assert len(occupancy) == 1
    assert occupancy[0]["total_seats"] == 3
    assert occupancy[0]["sold_tickets"] == 2
    assert occupancy[0]["occupancy_ratio"] == "0.6667"

    ratio = run_cli(["report", "payment-success", *report_range])
    assert ratio == {
        "total_attempts": 1,
        "success_count": 1,
        "failed_count": 0,
        "pending_count": 0,
        "success_ratio": "1.0000",
    }


def test_cli_payment_failure_and_retry(run_cli, cli_reservation_env):
    detail = reserve_cli(run_cli, cli_reservation_env)
    booking_id = str(detail["booking"]["booking_id"])

    failed = run_cli(payment_args(booking_id, result="failed"))
    assert failed["payment"]["status"] == "FAILED"
    assert failed["payment"]["paid_at"] is None
    assert failed["booking"]["status"] == "PENDING"

    success = run_cli(payment_args(booking_id))
    assert success["payment"]["status"] == "SUCCESS"
    history = run_cli(["payment", "history", "--booking-id", booking_id])
    assert [payment["status"] for payment in history] == ["SUCCESS", "FAILED"]


def test_cli_payment_rejects_mismatched_amount(run_cli, cli_reservation_env):
    detail = reserve_cli(run_cli, cli_reservation_env)
    booking_id = str(detail["booking"]["booking_id"])

    error = run_cli(payment_args(booking_id, amount="50000"), status=1)
    assert "total booking" in error
    assert run_cli(["payment", "history", "--booking-id", booking_id]) == []
    assert run_cli(["booking", "get", "--booking-id", booking_id])["status"] == "PENDING"


def test_cli_payment_missing_booking(run_cli, cli_reservation_env):
    error = run_cli(payment_args(str(2**63 - 1)), status=1)
    assert "tidak ditemukan" in error


def test_cli_report_rejects_invalid_range(run_cli):
    now = datetime.now(UTC).isoformat()
    error = run_cli(["report", "revenue", "--from", now, "--to", now], status=1)
    assert "lebih awal" in error


def test_cli_check_db(database, monkeypatch, capsys):
    monkeypatch.setattr(
        cli.Settings, "from_env", lambda: Settings(database_url="postgresql:///cli_test")
    )
    monkeypatch.setattr(cli, "Database", lambda settings: database)
    assert cli.main(["--check-db"]) == 0
    assert capsys.readouterr().out == "Koneksi PostgreSQL berhasil.\n"
