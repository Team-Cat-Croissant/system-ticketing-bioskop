"""Validasi domain katalog film dan jadwal tayang."""

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.shared.limits import MAX_MONEY_AMOUNT
from cinema_ticketing.shared.validators import required_text

AGE_RATINGS = frozenset({"SU", "13+", "17+", "21+"})
MAX_MOVIE_TITLE_LENGTH = 200
MAX_GENRE_LENGTH = 60
MAX_AGE_RATING_LENGTH = 10
MAX_DURATION_MINUTES = 600


def validate_movie_title(value: str) -> str:
    """Validasi judul film: wajib diisi, maksimal 200 karakter."""
    return required_text(value, "Judul film", max_length=MAX_MOVIE_TITLE_LENGTH)


def validate_duration_minutes(value: int) -> int:
    """Validasi durasi film dalam menit: positif dan masuk akal (1-600 menit)."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError("Durasi film harus berupa bilangan bulat.")
    if value <= 0:
        raise ValidationError("Durasi film harus lebih dari 0 menit.")
    if value > MAX_DURATION_MINUTES:
        raise ValidationError(f"Durasi film maksimal {MAX_DURATION_MINUTES} menit.")
    return value


def validate_genre(value: str | None) -> str | None:
    """Validasi genre film: opsional, maksimal 60 karakter."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > MAX_GENRE_LENGTH:
        raise ValidationError(f"Genre film maksimal {MAX_GENRE_LENGTH} karakter.")
    return cleaned


def validate_age_rating(value: str) -> str:
    """Validasi klasifikasi usia film: uppercase, maksimal 10 karakter."""
    cleaned = required_text(value, "Rating usia", max_length=MAX_AGE_RATING_LENGTH).upper()
    return cleaned


def validate_base_price(value: Decimal | str | int | float) -> Decimal:
    """Validasi harga dasar tiket: tidak boleh negatif, presisi 2 desimal."""
    try:
        price = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError("Harga dasar tiket tidak valid.") from exc

    if not price.is_finite() or price.copy_abs() > MAX_MONEY_AMOUNT:
        raise ValidationError("Harga dasar tiket di luar batas nominal yang didukung.")
    price = price.quantize(Decimal("0.01"))
    if price < 0:
        raise ValidationError("Harga dasar tiket tidak boleh bernilai negatif.")
    return price


def validate_showtime_range(starts_at: datetime, ends_at: datetime) -> None:
    """Validasi rentang waktu penayangan: tz-aware dan selesai setelah mulai."""
    if starts_at.tzinfo is None or ends_at.tzinfo is None:
        raise ValidationError("Waktu tayang harus menyertakan informasi timezone (tz-aware).")
    if ends_at <= starts_at:
        raise ValidationError("Waktu selesai penayangan harus setelah waktu mulai.")


def validate_future_showtime(starts_at: datetime) -> None:
    """Memastikan jadwal tayang baru berada di waktu mendatang."""
    if starts_at.tzinfo is None:
        raise ValidationError("Waktu mulai harus menyertakan timezone.")
    now = datetime.now(UTC)
    if starts_at <= now:
        raise ValidationError("Jadwal tayang baru harus dijadwalkan di waktu mendatang.")
