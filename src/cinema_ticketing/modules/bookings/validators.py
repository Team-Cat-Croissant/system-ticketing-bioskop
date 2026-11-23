"""Validator domain Booking & Ticket untuk memastikan integritas data sebelum diproses Service."""

import re
import secrets
from datetime import UTC, datetime

from cinema_ticketing.core.exceptions import ValidationError

# Pola regex kode booking: 4–32 karakter alfanumerik kapital, strip, atau underscore.
BOOKING_CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{4,32}$")

# Batas kuota maksimal kursi yang dapat dipesan dalam satu transaksi pemesanan.
MAX_SEATS_PER_BOOKING = 10

# Durasi standar (menit) penahanan kursi (hold) sebelum kedaluwarsa otomatis.
DEFAULT_EXPIRATION_MINUTES = 15


def generate_booking_code() -> str:
    """Generate kode booking unik dengan format BK-YYYYMMDDHHMM-XXXXXX."""
    timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M")
    suffix = secrets.token_hex(3).upper()
    return f"BK-{timestamp}-{suffix}"


def validate_booking_code(value: str) -> str:
    """Validasi format kode booking (4–32 karakter alfanumerik kapital, strip, atau underscore)."""
    if not isinstance(value, str):
        raise ValidationError("Kode booking harus berupa teks.")
    code = value.strip().upper()
    if not BOOKING_CODE_PATTERN.fullmatch(code):
        raise ValidationError(
            "Kode booking harus berupa 4–32 karakter alfanumerik "
            "(huruf kapital, angka, strip, atau underscore)."
        )
    return code


def validate_seat_selection(
    seat_ids: list[int], *, max_seats: int = MAX_SEATS_PER_BOOKING
) -> list[int]:
    """Validasi pilihan kursi: tidak boleh kosong, tidak boleh duplikat, dan dalam kuota batas."""
    if not isinstance(seat_ids, (list, tuple, set)):
        raise ValidationError("Daftar kursi harus berupa list atau kumpulan bilangan bulat.")

    seats_list = list(seat_ids)
    if not seats_list:
        raise ValidationError("Daftar kursi yang dipesan tidak boleh kosong.")

    for seat_id in seats_list:
        if not isinstance(seat_id, int) or isinstance(seat_id, bool) or seat_id <= 0:
            raise ValidationError("ID kursi harus bilangan bulat positif.")

    if len(seats_list) != len(set(seats_list)):
        raise ValidationError("Daftar kursi memuat kursi duplikat dalam satu pemesanan.")

    if len(seats_list) > max_seats:
        raise ValidationError(f"Maksimal pemesanan adalah {max_seats} kursi per transaksi.")

    return seats_list


def validate_expiration_minutes(minutes: int) -> int:
    """Validasi durasi hold reservasi tiket (harus bilangan bulat 1–60 menit)."""
    if not isinstance(minutes, int) or isinstance(minutes, bool) or not 1 <= minutes <= 60:
        raise ValidationError(
            "Durasi hold reservasi harus berupa bilangan bulat antara 1–60 menit."
        )
    return minutes
