import re

from cinema_ticketing.core.exceptions import ValidationError


def required_text(value: str, label: str, *, max_length: int = 120) -> str:
    value = value.strip()
    if not value or len(value) > max_length:
        raise ValidationError(f"{label} wajib diisi, maksimal {max_length} karakter.")
    return value


def normalize_email(value: str) -> str:
    value = required_text(value, "Email", max_length=160).lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise ValidationError("Format email tidak valid.")
    return value


def normalize_phone(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    value = re.sub(r"[\s()-]", "", value.strip())
    if not re.fullmatch(r"\+?[0-9]{8,15}", value):
        raise ValidationError("Nomor telepon harus berisi 8–15 digit dengan awalan + opsional.")
    return value
