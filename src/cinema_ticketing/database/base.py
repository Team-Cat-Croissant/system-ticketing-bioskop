"""Kontrak identitas objek; nama primary key sebenarnya mengikuti ERD."""

from abc import ABC, abstractmethod


class Record(ABC):
    @property
    @abstractmethod
    def id(self) -> int:
        """Alias baca untuk customer_id, booking_id, dan primary key domain lainnya."""
