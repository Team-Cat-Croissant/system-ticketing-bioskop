"""Validasi domain mengikuti ukuran kolom ERD, tanpa aturan karakter username baru."""

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.modules.customers.limits import (
    PROFILE_ABOUT_MAX_LENGTH,
    PROFILE_DESCRIPTION_MAX_LENGTH,
    PROFILE_FULL_NAME_MAX_LENGTH,
    USERNAME_MAX_LENGTH,
)
from cinema_ticketing.modules.customers.models import ProfileData
from cinema_ticketing.shared.limits import MAX_BIGINT
from cinema_ticketing.shared.validators import normalize_email, normalize_phone
from cinema_ticketing.shared.validators import required_text as validate_text


def validate_id(value: int) -> int:
    if type(value) is not int or not 1 <= value <= MAX_BIGINT:
        raise ValidationError("ID harus bilangan bulat positif dalam rentang BIGINT.")
    return value


def validate_customer(username: str, email: str, phone: str | None) -> tuple[str, str, str | None]:
    return (
        validate_text(username, "Username", max_length=USERNAME_MAX_LENGTH),
        normalize_email(email),
        normalize_phone(phone),
    )


def validate_profile(data: ProfileData) -> ProfileData:
    if not isinstance(data, ProfileData):
        raise ValidationError("Data profil harus berupa ProfileData.")

    def optional(value: str | None, label: str, limit: int) -> str | None:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return validate_text(value, label, max_length=limit)

    return ProfileData(
        full_name=optional(data.full_name, "Nama lengkap", PROFILE_FULL_NAME_MAX_LENGTH),
        description=optional(data.description, "Deskripsi", PROFILE_DESCRIPTION_MAX_LENGTH),
        about=optional(data.about, "Tentang", PROFILE_ABOUT_MAX_LENGTH),
    )
