"""Definisi perintah, argumen bersama, dan validasi sintaks CLI."""

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cinema_ticketing.cli import commands
from cinema_ticketing.cli.commands import CommandHandler
from cinema_ticketing.core.access import StaffRole
from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.modules.bookings.validators import (
    DEFAULT_EXPIRATION_MINUTES,
    MAX_SEATS_PER_BOOKING,
    validate_booking_code,
    validate_expiration_minutes,
)
from cinema_ticketing.modules.customers.limits import (
    PROFILE_ABOUT_MAX_LENGTH,
    PROFILE_DESCRIPTION_MAX_LENGTH,
    PROFILE_FULL_NAME_MAX_LENGTH,
)
from cinema_ticketing.modules.customers.validators import validate_id
from cinema_ticketing.modules.movies.validators import (
    validate_base_price,
    validate_duration_minutes,
)
from cinema_ticketing.modules.payments.validators import (
    validate_payment_amount,
    validate_payment_method,
    validate_payment_reference,
)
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


def _cinema_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _studio_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _seat_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _movie_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _showtime_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _booking_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _ticket_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _payment_id(value: str) -> int:
    return _integer_argument(value, validate_id)


def _payment_amount(value: str) -> Decimal:
    try:
        return validate_payment_amount(value)
    except ValidationError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _payment_method(value: str) -> str:
    try:
        return validate_payment_method(value)
    except ValidationError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _payment_reference(value: str) -> str:
    try:
        return validate_payment_reference(value)
    except ValidationError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _expiration_minutes(value: str) -> int:
    return _integer_argument(value, validate_expiration_minutes)


def _booking_code(value: str) -> str:
    try:
        return validate_booking_code(value)
    except ValidationError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _limit(value: str) -> int:
    return _integer_argument(value, validate_limit)


def _offset(value: str) -> int:
    return _integer_argument(value, validate_offset)


def _duration_arg(value: str) -> int:
    return _integer_argument(value, validate_duration_minutes)


def _price_arg(value: str) -> str:
    try:
        validate_base_price(value)
    except ValidationError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return value


def _iso_datetime(value: str) -> str:
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            raise ValidationError("Waktu harus menyertakan timezone (misal: +07:00 atau Z).")
    except Exception as exc:
        raise argparse.ArgumentTypeError(f"Format datetime tidak valid: {exc}") from exc
    return value


# ---------------- ARGUMENT GROUPS ----------------


def _add_customer_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--customer-id", type=_customer_id, required=True)


def _add_cinema_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--cinema-id", type=_cinema_id, required=True)


def _add_studio_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--studio-id", type=_studio_id, required=True)


def _add_seat_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--seat-id", type=_seat_id, required=True)


def _add_movie_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--movie-id", type=_movie_id, required=True)


def _add_showtime_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--showtime-id", type=_showtime_id, required=True)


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


# Cinema argument groups
def _add_cinema_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--name", required=True, help="Nama cabang bioskop")
    parser.add_argument("--address", required=True, help="Alamat cabang bioskop")
    parser.add_argument("--city", help="Kota lokasi bioskop")


def _add_cinema_update_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--name", help="Nama baru cabang bioskop")
    parser.add_argument("--address", help="Alamat baru cabang bioskop")
    parser.add_argument("--city", help="Kota baru cabang bioskop")


def _add_cinema_filter(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--city", help="Filter berdasarkan kota")


# Studio argument groups
def _add_studio_create_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--cinema-id", type=_cinema_id, required=True, help="ID bioskop")
    parser.add_argument("--studio-name", required=True, help="Nama studio (e.g. Studio 1)")
    parser.add_argument("--studio-type", default="REGULAR", help="Tipe studio (REGULAR, VIP, IMAX)")


def _add_studio_update_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--studio-name", help="Nama baru studio")
    parser.add_argument("--studio-type", help="Tipe baru studio")


def _add_active_filter(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--active", choices=("true", "all"), default="true")


# Seat argument groups
def _add_seat_create_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--studio-id", type=_studio_id, required=True, help="ID studio")
    parser.add_argument("--seat-row", required=True, help="Baris kursi (A, B, C, ...)")
    parser.add_argument("--seat-number", type=int, required=True, help="Nomor kursi (1, 2, ...)")
    parser.add_argument("--seat-class", default="REGULAR", help="Kelas kursi")


def _add_seat_generate_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--studio-id", type=_studio_id, required=True, help="ID studio")
    parser.add_argument("--rows", required=True, help="Baris kursi (misal: A-D atau A,B,C,D)")
    parser.add_argument("--seats-per-row", type=int, required=True, help="Jumlah kursi per baris")
    parser.add_argument("--seat-class", default="REGULAR", help="Kelas kursi")


# Movie argument groups
def _add_movie_create_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--title", required=True, help="Judul film")
    parser.add_argument(
        "--duration-minutes", type=_duration_arg, required=True, help="Durasi dalam menit"
    )
    parser.add_argument("--genre", help="Genre film")
    parser.add_argument("--age-rating", default="SU", help="Rating usia (SU, 13+, 17+, 21+)")


def _add_movie_update_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--title", help="Judul baru film")
    parser.add_argument("--duration-minutes", type=_duration_arg, help="Durasi baru film")
    parser.add_argument("--genre", help="Genre baru film")
    parser.add_argument("--age-rating", help="Rating usia baru film")


def _add_movie_search(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--genre", help="Filter berdasarkan genre")
    parser.add_argument("--search", help="Cari substring judul film")


# Showtime argument groups
def _add_showtime_create_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--movie-id", type=_movie_id, required=True, help="ID film")
    parser.add_argument("--studio-id", type=_studio_id, required=True, help="ID studio")
    parser.add_argument(
        "--starts-at",
        type=_iso_datetime,
        required=True,
        help="Waktu mulai (ISO-8601 dengan timezone)",
    )
    parser.add_argument("--base-price", type=_price_arg, required=True, help="Harga dasar tiket")
    parser.add_argument(
        "--ends-at",
        type=_iso_datetime,
        help="Waktu selesai opsional (dihitung otomatis dari durasi)",
    )


def _add_showtime_filter_fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--movie-id", type=_movie_id, help="Filter berdasarkan ID film")
    parser.add_argument("--studio-id", type=_studio_id, help="Filter berdasarkan ID studio")


def _add_booking_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--booking-id", type=_booking_id, required=True)


def _add_ticket_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--ticket-id", type=_ticket_id, required=True)


def _add_booking_create_fields(parser: argparse.ArgumentParser) -> None:
    customer = parser.add_mutually_exclusive_group(required=True)
    customer.add_argument("--customer-id", type=_customer_id, help="ID pelanggan terdaftar")
    customer.add_argument("--walk-in", action="store_true", help="Penjualan untuk pelanggan umum")
    _add_showtime_id(parser)
    parser.add_argument(
        "--seat-ids",
        type=_seat_id,
        nargs="+",
        required=True,
        help=f"ID kursi dipisahkan spasi; maksimal {MAX_SEATS_PER_BOOKING} kursi unik",
    )
    parser.add_argument(
        "--expires-in-minutes",
        type=_expiration_minutes,
        default=DEFAULT_EXPIRATION_MINUTES,
        help="Durasi reservasi 1–60 menit (default: 15)",
    )
    parser.add_argument(
        "--booking-code", type=_booking_code, help="Opsional; otomatis jika diabaikan"
    )


def _add_booking_customer_filter(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--customer-id", type=_customer_id, help="Filter riwayat pelanggan")


def _add_booking_code(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--booking-code", type=_booking_code, required=True)


def _add_batch_limit(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--limit", type=_limit, default=DEFAULT_PAGE_SIZE)


# Payment argument groups
def _add_payment_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--payment-id", type=_payment_id, required=True)


def _add_payment_fields(parser: argparse.ArgumentParser) -> None:
    _add_booking_id(parser)
    parser.add_argument("--amount", type=_payment_amount, required=True, help="Nominal pembayaran")
    parser.add_argument(
        "--method", type=_payment_method, required=True, help="Metode pembayaran (CARD, CASH, ...)"
    )
    parser.add_argument(
        "--reference",
        type=_payment_reference,
        help="Referensi provider opsional; otomatis jika diabaikan",
    )
    parser.add_argument(
        "--result",
        choices=("success", "failed"),
        default="success",
        help="Hasil simulasi pembayaran (default: success)",
    )
    parser.add_argument(
        "--paid-at",
        type=_iso_datetime,
        help="Waktu pembayaran ISO-8601 dengan timezone; default sekarang",
    )


# Report argument groups
def _add_report_range(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--from",
        dest="start",
        type=_iso_datetime,
        required=True,
        help="Awal rentang laporan (ISO-8601 dengan timezone)",
    )
    parser.add_argument(
        "--to",
        dest="end",
        type=_iso_datetime,
        required=True,
        help="Akhir rentang laporan (ISO-8601 dengan timezone, eksklusif)",
    )


# ---------------- ACTIONS ----------------

BOOKING_ACTIONS = (
    Action(
        "create",
        "Reservasi satu atau beberapa kursi",
        commands.create_booking,
        (_add_booking_create_fields,),
    ),
    Action(
        "list",
        "Daftar booking atau riwayat pelanggan",
        commands.list_bookings,
        (_add_pagination, _add_booking_customer_filter),
    ),
    Action("get", "Ambil booking berdasarkan ID", commands.get_booking, (_add_booking_id,)),
    Action(
        "detail", "Ambil booking beserta tiket", commands.get_booking_detail, (_add_booking_id,)
    ),
    Action(
        "find-code",
        "Cari booking beserta tiket berdasarkan kode",
        commands.find_booking_by_code,
        (_add_booking_code,),
    ),
    Action(
        "cancel",
        "Batalkan reservasi dan bebaskan kursi",
        commands.cancel_booking,
        (_add_booking_id,),
    ),
    Action(
        "expire",
        "Akhiri reservasi yang sudah kedaluwarsa",
        commands.expire_booking,
        (_add_booking_id,),
    ),
    Action(
        "expire-stale",
        "Bersihkan reservasi kedaluwarsa secara batch",
        commands.expire_stale_bookings,
        (_add_batch_limit,),
    ),
    Action(
        "validate-payable",
        "Periksa kelayakan pembayaran tanpa mengubah status",
        commands.validate_booking_payable,
        (_add_booking_id,),
    ),
)

TICKET_ACTIONS = (
    Action("get", "Ambil tiket berdasarkan ID", commands.get_ticket, (_add_ticket_id,)),
    Action("list", "Daftar tiket seluruh status", commands.list_tickets, (_add_pagination,)),
    Action(
        "list-by-booking",
        "Daftar tiket pada booking",
        commands.list_tickets_by_booking,
        (_add_booking_id,),
    ),
    Action(
        "list-by-showtime",
        "Daftar tiket pada jadwal seluruh status",
        commands.list_tickets_by_showtime,
        (_add_showtime_id,),
    ),
)

PAYMENT_ACTIONS = (
    Action(
        "process",
        "Simulasikan satu percobaan pembayaran booking",
        commands.process_payment,
        (_add_payment_fields,),
    ),
    Action("get", "Ambil payment berdasarkan ID", commands.get_payment, (_add_payment_id,)),
    Action(
        "list",
        "Daftar seluruh percobaan pembayaran",
        commands.list_payments,
        (_add_pagination,),
    ),
    Action(
        "history",
        "Riwayat percobaan pembayaran sebuah booking",
        commands.payment_history,
        (_add_booking_id, _add_pagination),
    ),
)

REPORT_ACTIONS = (
    Action(
        "revenue",
        "Laporan pendapatan per hari",
        commands.report_revenue,
        (_add_report_range,),
    ),
    Action(
        "tickets",
        "Laporan tiket terjual per film",
        commands.report_tickets,
        (_add_report_range,),
    ),
    Action(
        "occupancy",
        "Laporan okupansi kursi per jadwal",
        commands.report_occupancy,
        (_add_report_range,),
    ),
    Action(
        "payment-success",
        "Rasio keberhasilan percobaan pembayaran",
        commands.report_payment_success,
        (_add_report_range,),
    ),
)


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

CINEMA_ACTIONS = (
    Action("create", "Tambah cabang bioskop", commands.create_cinema, (_add_cinema_fields,)),
    Action(
        "list",
        "Daftar bioskop aktif",
        commands.list_cinemas,
        (_add_pagination, _add_cinema_filter),
    ),
    Action("get", "Ambil bioskop berdasarkan ID", commands.get_cinema, (_add_cinema_id,)),
    Action(
        "update",
        "Ubah data bioskop",
        commands.update_cinema,
        (_add_cinema_id, _add_cinema_update_fields),
    ),
    Action(
        "deactivate",
        "Nonaktifkan bioskop beserta seluruh studio dan kursinya (cascade soft-delete)",
        commands.deactivate_cinema,
        (_add_cinema_id,),
    ),
)

STUDIO_ACTIONS = (
    Action(
        "create",
        "Tambah studio di bioskop",
        commands.create_studio,
        (_add_studio_create_fields,),
    ),
    Action(
        "list",
        "Daftar studio per bioskop",
        commands.list_studios,
        (_add_cinema_id, _add_active_filter),
    ),
    Action("get", "Ambil studio berdasarkan ID", commands.get_studio, (_add_studio_id,)),
    Action(
        "update",
        "Ubah nama atau tipe studio",
        commands.update_studio,
        (_add_studio_id, _add_studio_update_fields),
    ),
    Action(
        "deactivate",
        "Nonaktifkan studio beserta kursinya",
        commands.deactivate_studio,
        (_add_studio_id,),
    ),
    Action(
        "layout",
        "Ambil denah kursi terstruktur untuk studio",
        commands.get_studio_layout,
        (_add_studio_id,),
    ),
)

SEAT_ACTIONS = (
    Action("create", "Tambah kursi tunggal", commands.create_seat, (_add_seat_create_fields,)),
    Action(
        "generate",
        "Buat denah kursi studio",
        commands.generate_seats,
        (_add_seat_generate_fields,),
    ),
    Action(
        "list",
        "Daftar kursi fisik per studio",
        commands.list_seats,
        (_add_studio_id, _add_active_filter),
    ),
    Action("deactivate", "Nonaktifkan kursi", commands.deactivate_seat, (_add_seat_id,)),
)

MOVIE_ACTIONS = (
    Action(
        "create",
        "Tambah film baru ke katalog",
        commands.create_movie,
        (_add_movie_create_fields,),
    ),
    Action(
        "list",
        "Daftar katalog film aktif",
        commands.list_movies,
        (_add_pagination, _add_movie_search),
    ),
    Action("get", "Ambil detail film berdasarkan ID", commands.get_movie, (_add_movie_id,)),
    Action(
        "update",
        "Ubah data katalog film",
        commands.update_movie,
        (_add_movie_id, _add_movie_update_fields),
    ),
    Action(
        "deactivate",
        "Nonaktifkan film dan batalkan jadwal mendatang",
        commands.deactivate_movie,
        (_add_movie_id,),
    ),
)

SHOWTIME_ACTIONS = (
    Action(
        "create",
        "Jadwalkan penayangan film di studio dengan deteksi bentrok jadwal",
        commands.create_showtime,
        (_add_showtime_create_fields,),
    ),
    Action(
        "list",
        "Daftar jadwal tayang mendatang",
        commands.list_showtimes,
        (_add_pagination, _add_showtime_filter_fields),
    ),
    Action("get", "Ambil jadwal berdasarkan ID", commands.get_showtime, (_add_showtime_id,)),
    Action("cancel", "Batalkan jadwal penayangan", commands.cancel_showtime, (_add_showtime_id,)),
    Action(
        "complete",
        "Tandai jadwal penayangan telah selesai",
        commands.complete_showtime,
        (_add_showtime_id,),
    ),
    Action(
        "availability",
        "Lihat ketersediaan kursi real-time untuk jadwal tayang",
        commands.get_showtime_availability,
        (_add_showtime_id,),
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
        description="Cinema Ticketing Management System CLI.",
        epilog="Gunakan MODUL AKSI --help untuk melihat argumen.",
    )
    parser.add_argument("--check-db", action="store_true", help="Periksa koneksi PostgreSQL")
    parser.add_argument("--staff", metavar="USERNAME", help="Username akun staf")
    modules = parser.add_subparsers(dest="command", title="modul")

    customer = modules.add_parser("customer", help="Kelola pelanggan")
    profile = modules.add_parser("profile", help="Kelola profil melalui customer ID")
    cinema = modules.add_parser("cinema", help="Kelola bioskop")
    studio = modules.add_parser("studio", help="Kelola studio bioskop")
    seat = modules.add_parser("seat", help="Kelola kursi fisik studio")
    movie = modules.add_parser("movie", help="Kelola katalog film")
    showtime = modules.add_parser("showtime", help="Kelola jadwal tayang dan ketersediaan")
    booking = modules.add_parser("booking", help="Kelola reservasi dan riwayat pemesanan")
    ticket = modules.add_parser("ticket", help="Lihat tiket berdasarkan booking atau jadwal")
    payment = modules.add_parser("payment", help="Proses dan riwayat pembayaran simulasi")
    report = modules.add_parser("report", help="Laporan pendapatan, tiket, okupansi, payment")
    staff = modules.add_parser("staff", help="Kelola akun staf sebagai pemilik database")
    staff_actions = staff.add_subparsers(dest="action", required=True)
    create_staff = staff_actions.add_parser("create", help="Buat akun staf")
    create_staff.add_argument("--username", required=True)
    create_staff.add_argument("--role", type=StaffRole, choices=list(StaffRole), required=True)
    deactivate_staff = staff_actions.add_parser("deactivate", help="Nonaktifkan akun staf")
    deactivate_staff.add_argument("--username", required=True)

    _register_actions(customer, CUSTOMER_ACTIONS)
    _register_actions(profile, PROFILE_ACTIONS)
    _register_actions(cinema, CINEMA_ACTIONS)
    _register_actions(studio, STUDIO_ACTIONS)
    _register_actions(seat, SEAT_ACTIONS)
    _register_actions(movie, MOVIE_ACTIONS)
    _register_actions(showtime, SHOWTIME_ACTIONS)
    _register_actions(booking, BOOKING_ACTIONS)
    _register_actions(ticket, TICKET_ACTIONS)
    _register_actions(payment, PAYMENT_ACTIONS)
    _register_actions(report, REPORT_ACTIONS)

    return parser
