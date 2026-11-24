"""Validasi input domain payment: nominal, metode, dan referensi provider."""

import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.shared.limits import MAX_MONEY_AMOUNT
from cinema_ticketing.shared.validators import required_text

CENT = Decimal("0.01")
MIN_PAYMENT_AMOUNT = CENT
MAX_PAYMENT_AMOUNT = MAX_MONEY_AMOUNT
MAX_PAYMENT_METHOD_LENGTH = 24
MAX_PAYMENT_REFERENCE_LENGTH = 100

_METHOD_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9_-]*")


def validate_payment_amount(value: Decimal | int | str) -> Decimal:
    """Nominal harus positif, maksimal NUMERIC(12,2), dan maksimal dua desimal."""
    if value is None or isinstance(value, bool):
        raise ValidationError("Nominal pembayaran wajib diisi dengan angka.")
    if isinstance(value, str) and not value.strip():
        raise ValidationError("Nominal pembayaran wajib diisi dengan angka.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError("Nominal pembayaran harus berupa angka yang valid.") from exc
    if not amount.is_finite():
        raise ValidationError("Nominal pembayaran harus berupa angka berhingga.")
    if amount > MAX_PAYMENT_AMOUNT:
        raise ValidationError("Nominal pembayaran melebihi batas NUMERIC(12,2).")
    if amount <= 0:
        raise ValidationError("Nominal pembayaran harus lebih besar dari nol.")
    rounded = amount.quantize(CENT)
    if amount != rounded:
        raise ValidationError("Nominal pembayaran maksimal dua angka desimal.")
    return rounded


def validate_payment_method(value: str) -> str:
    """Metode pembayaran disimpan uppercase, 1–24 karakter alfanumerik/underscore/dash."""
    method = required_text(value, "Metode pembayaran", max_length=MAX_PAYMENT_METHOD_LENGTH)
    normalized = method.upper()
    if not _METHOD_PATTERN.fullmatch(normalized):
        raise ValidationError(
            "Metode pembayaran hanya boleh berisi huruf, angka, garis bawah, atau tanda hubung."
        )
    return normalized


def validate_payment_reference(value: str | None) -> str:
    """Referensi provider opsional; bila kosong, service membuat referensi simulasi."""
    if value is None:
        return generate_payment_reference()
    reference = required_text(
        value, "Referensi pembayaran", max_length=MAX_PAYMENT_REFERENCE_LENGTH
    )
    if any(character.isspace() for character in reference):
        raise ValidationError("Referensi pembayaran tidak boleh mengandung spasi.")
    return reference


def generate_payment_reference() -> str:
    """Membuat referensi unik berformat PAY-<waktu>-<acak>."""
    timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    return f"PAY-{timestamp}-{uuid4().hex[:12].upper()}"
