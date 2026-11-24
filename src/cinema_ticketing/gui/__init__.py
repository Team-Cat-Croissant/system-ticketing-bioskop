"""Antarmuka desktop Tkinter; aturan bisnis tetap berada di service."""

from datetime import UTC, datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7), "WIB")


def format_wib(value: datetime | None) -> str:
    if value is None:
        return "—"
    aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    return aware.astimezone(WIB).strftime("%d-%m-%Y %H:%M WIB")


def customer_label(customer_id: int | None) -> str:
    return "Pelanggan umum" if customer_id is None else f"Pelanggan #{customer_id}"
