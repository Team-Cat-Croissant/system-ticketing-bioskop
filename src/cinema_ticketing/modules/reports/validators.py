"""Validasi rentang waktu laporan."""

from datetime import datetime

from cinema_ticketing.core.exceptions import ValidationError


def validate_report_range(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    """Rentang wajib timezone-aware dan start harus lebih awal daripada end."""
    for label, value in (("Waktu awal", start), ("Waktu akhir", end)):
        if not isinstance(value, datetime):
            raise ValidationError(f"{label} harus berupa datetime.")
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValidationError(f"{label} harus menyertakan timezone.")
    if start >= end:
        raise ValidationError("Waktu awal laporan harus lebih awal daripada waktu akhir.")
    return start, end
