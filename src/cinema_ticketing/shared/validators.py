import re

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.shared.limits import (
    DEFAULT_TEXT_MAX_LENGTH,
    EMAIL_MAX_LENGTH,
    MAX_BIGINT,
    MAX_PAGE_SIZE,
    PHONE_MAX_DIGITS,
    PHONE_MIN_DIGITS,
)


def required_text(value: str, label: str, *, max_length: int = DEFAULT_TEXT_MAX_LENGTH) -> str:
    if not isinstance(value, str) or "\x00" in value:
        raise ValidationError(f"{label} harus berupa teks tanpa karakter NUL.")
    value = value.strip()
    if not value or len(value) > max_length:
        raise ValidationError(f"{label} wajib diisi, maksimal {max_length} karakter.")
    return value


def normalize_email(value: str) -> str:
    if not isinstance(value, str):
        raise ValidationError("Email harus berupa teks.")
    # Lowercase Unicode dapat menambah jumlah karakter; ukur hasil yang akan disimpan.
    value = required_text(value.lower(), "Email", max_length=EMAIL_MAX_LENGTH)
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise ValidationError("Format email tidak valid.")
    return value


def normalize_phone(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or "\x00" in value:
        raise ValidationError("Telepon harus berupa teks tanpa karakter NUL atau None.")
    if not value.strip():
        return None
    value = re.sub(r"[\s()-]", "", value.strip())
    if not re.fullmatch(rf"\+?[0-9]{{{PHONE_MIN_DIGITS},{PHONE_MAX_DIGITS}}}", value):
        raise ValidationError(
            f"Nomor telepon harus berisi {PHONE_MIN_DIGITS}–{PHONE_MAX_DIGITS} digit "
            "dengan awalan + opsional."
        )
    return value


def validate_limit(value: int) -> int:
    if type(value) is not int or not 1 <= value <= MAX_PAGE_SIZE:
        raise ValidationError(f"Limit harus bilangan bulat 1–{MAX_PAGE_SIZE}.")
    return value


def validate_offset(value: int) -> int:
    if type(value) is not int or not 0 <= value <= MAX_BIGINT:
        raise ValidationError("Offset harus bilangan bulat nonnegatif dalam rentang BIGINT.")
    return value


def validate_pagination(limit: int, offset: int) -> None:
    validate_limit(limit)
    validate_offset(offset)
