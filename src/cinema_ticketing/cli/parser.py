"""Definisi perintah, argumen bersama, dan validasi sintaks CLI."""

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from cinema_ticketing.cli import commands
from cinema_ticketing.cli.commands import CommandHandler
from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.modules.customers.limits import (
    PROFILE_ABOUT_MAX_LENGTH,
    PROFILE_DESCRIPTION_MAX_LENGTH,
    PROFILE_FULL_NAME_MAX_LENGTH,
)
from cinema_ticketing.modules.customers.validators import validate_id
from cinema_ticketing.shared.limits import DEFAULT_PAGE_SIZE
from cinema_ticketing.shared.validators import validate_limit, validate_offset

ArgumentGroup = Callable[[argparse.ArgumentParser], None]


@dataclass(frozen=True)
class Action:
    name: str
    description: str
    handler: CommandHandler
    argument_groups: tuple[ArgumentGroup, ...] = ()


def _integer_argument(value: str, validator: Callable[[int], int]) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Nilai harus berupa bilangan bulat.") from exc
    try:
        return validator(number)
    except ValidationError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _customer_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _limit(value: str) -> int:
    return _integer_argument(value, validate_limit)


def _offset(value: str) -> int:
    return _integer_argument(value, validate_offset)


def _add_customer_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--customer-id", type=_customer_id, required=True)


def _add_email(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--email", required=True)


def _add_customer_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--username", required=True)
    _add_email(parser)
    parser.add_argument(
        "--phone", help="Telepon opsional; jika diabaikan saat update, nomor lama dikosongkan"
    )


def _add_profile_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--full-name",
        help=f"Nama lengkap opsional, maksimal {PROFILE_FULL_NAME_MAX_LENGTH} karakter",
    )
    parser.add_argument(
        "--description",
        help=f"Deskripsi opsional, maksimal {PROFILE_DESCRIPTION_MAX_LENGTH} karakter",
    )
    parser.add_argument(
        "--about", help=f"Tentang pelanggan, maksimal {PROFILE_ABOUT_MAX_LENGTH} karakter"
    )


def _add_pagination(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--limit", type=_limit, default=DEFAULT_PAGE_SIZE)
    parser.add_argument("--offset", type=_offset, default=0)


def _add_search_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--query", required=True)
    parser.add_argument("--active", choices=("true", "false", "all"), default="all")


def _add_active_status(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--active", choices=("true", "false"), required=True)


CUSTOMER_ACTIONS = (
    Action("create", "Buat customer", commands.create_customer, (_add_customer_fields,)),
    Action(
        "list", "Daftar customer aktif dan nonaktif", commands.list_customers, (_add_pagination,)
    ),
    Action("get", "Ambil customer berdasarkan ID", commands.get_customer, (_add_customer_id,)),
    Action(
        "detail", "Ambil customer beserta profil", commands.get_customer_detail, (_add_customer_id,)
    ),
    Action(
        "find-email",
        "Cari customer dengan email persis",
        commands.find_customer_by_email,
        (_add_email,),
    ),
    Action(
        "search",
        "Cari substring username/email",
        commands.search_customers,
        (_add_pagination, _add_search_fields),
    ),
    Action(
        "update",
        "Ganti username/email/phone customer",
        commands.update_customer,
        (_add_customer_id, _add_customer_fields),
    ),
    Action(
        "delete",
        "Hapus customer dan profil jika belum memiliki booking",
        commands.delete_customer,
        (_add_customer_id,),
    ),
    Action("activate", "Aktifkan customer", commands.activate_customer, (_add_customer_id,)),
    Action(
        "deactivate",
        "Nonaktifkan customer tanpa menghapus histori",
        commands.deactivate_customer,
        (_add_customer_id,),
    ),
    Action(
        "set-active",
        "Tetapkan status aktif customer",
        commands.set_customer_active,
        (_add_customer_id, _add_active_status),
    ),
    Action(
        "create-with-profile",
        "Buat customer dan profil dalam satu transaksi",
        commands.create_customer_with_profile,
        (_add_customer_fields, _add_profile_fields),
    ),
    Action(
        "update-with-profile",
        "Ganti customer dan profil dalam satu transaksi",
        commands.update_customer_with_profile,
        (_add_customer_id, _add_customer_fields, _add_profile_fields),
    ),
)

PROFILE_ACTIONS = (
    Action(
        "create",
        "Buat profil customer; profil ganda ditolak",
        commands.create_profile,
        (_add_customer_id, _add_profile_fields),
    ),
    Action("get", "Ambil profil customer", commands.get_profile, (_add_customer_id,)),
    Action(
        "update",
        "Ganti field profil; field yang diabaikan dikosongkan",
        commands.update_profile,
        (_add_customer_id, _add_profile_fields),
    ),
    Action(
        "delete",
        "Hapus profil tanpa menghapus customer",
        commands.delete_profile,
        (_add_customer_id,),
    ),
)


def _register_actions(parser: argparse.ArgumentParser, actions: Sequence[Action]) -> None:
    subparsers = parser.add_subparsers(dest="action", required=True, title="action")
    for action in actions:
        operation = subparsers.add_parser(
            action.name, help=action.description, description=action.description
        )
        for add_arguments in action.argument_groups:
            add_arguments(operation)
        operation.set_defaults(handler=action.handler)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Cinema Ticketing Management System — customer dan profile.",
        epilog=(
            "Contoh: %(prog)s customer search --query yusep | %(prog)s profile get --customer-id 1"
        ),
    )
    parser.add_argument("--check-db", action="store_true", help="Periksa koneksi PostgreSQL")
    modules = parser.add_subparsers(dest="command", title="modul")
    customer = modules.add_parser("customer", help="Kelola pelanggan")
    profile = modules.add_parser("profile", help="Kelola profil melalui customer ID")
    _register_actions(customer, CUSTOMER_ACTIONS)
    _register_actions(profile, PROFILE_ACTIONS)
    return parser
