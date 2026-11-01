import pytest

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.shared.validators import normalize_email, normalize_phone, required_text


def test_normalize_email() -> None:
    assert normalize_email("  DEMO@Example.COM  ") == "demo@example.com"


def test_email_length_is_checked_after_unicode_normalization() -> None:
    email = "İ" * 148 + "@example.com"
    assert len(email) == 160
    with pytest.raises(ValidationError, match="160"):
        normalize_email(email)


def test_unicode_email_at_normalized_column_boundary_is_accepted() -> None:
    normalized = normalize_email("İ" * 74 + "@example.com")
    assert len(normalized) == 160
    assert normalized == "i\u0307" * 74 + "@example.com"


@pytest.mark.parametrize("value", ["", "abc", "a@b", "a b@example.com", "a@@example.com"])
def test_invalid_email(value: str) -> None:
    with pytest.raises(ValidationError):
        normalize_email(value)


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, None),
        ("", None),
        ("  ", None),
        ("+62 (812) 3456-7890", "+6281234567890"),
    ],
)
def test_normalize_phone(value, expected) -> None:
    assert normalize_phone(value) == expected


@pytest.mark.parametrize("value", ["123", "abc12345678", "1234567890123456", "++62812345678"])
def test_invalid_phone(value: str) -> None:
    with pytest.raises(ValidationError):
        normalize_phone(value)


def test_required_text_trims_and_limits() -> None:
    assert required_text(" Nama ", "Nama") == "Nama"
    with pytest.raises(ValidationError):
        required_text("   ", "Nama")
    with pytest.raises(ValidationError):
        required_text("A" * 121, "Nama")
