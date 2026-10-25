"""Objek data biasa; definisi skema berada dalam migrations/*.sql."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, kw_only=True)
class Record:
    id: int
    created_at: datetime
    updated_at: datetime
