"""Dataclass sesuai ERD_Final_Sistem_Ticketing_Bioskop.drawio."""

from dataclasses import dataclass
from datetime import datetime

from cinema_ticketing.database.base import Record


@dataclass(frozen=True, kw_only=True)
class Customer(Record):
    customer_id: int
    username: str
    email: str
    phone: str | None
    created_at: datetime
    is_active: bool = True

    @property
    def id(self) -> int:
        return self.customer_id


@dataclass(frozen=True, kw_only=True)
class Profile(Record):
    profile_id: int
    customer_id: int
    full_name: str | None
    description: str | None
    about: str | None
    created_at: datetime

    @property
    def id(self) -> int:
        return self.profile_id


@dataclass(frozen=True, kw_only=True)
class ProfileData:
    """Input profil; None atau teks kosong mengosongkan field opsional."""

    full_name: str | None = None
    description: str | None = None
    about: str | None = None


@dataclass(frozen=True, kw_only=True)
class CustomerDetail:
    customer: Customer
    profile: Profile | None
