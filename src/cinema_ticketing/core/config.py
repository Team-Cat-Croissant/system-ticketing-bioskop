"""Konfigurasi dibaca saat startup, bukan saat module diimpor."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict

from cinema_ticketing.core.exceptions import ConfigurationError

DATABASE_SCHEMA = "system_ticketing_bioskop"


@dataclass(frozen=True)
class Settings:
    database_url: str
    app_name: str = "Cinema Ticketing Management System"

    def __post_init__(self) -> None:
        # Kompatibilitas .env lama; psycopg menerima URI PostgreSQL standar.
        url = self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        try:
            if not url.startswith(("postgresql://", "postgres://")):
                raise ValueError
            options = conninfo_to_dict(url)
            if not options.get("dbname"):
                raise ValueError
            for port in options.get("port", "").split(","):
                if port and (not port.isdigit() or not 1 <= int(port) <= 65535):
                    raise ValueError
        except (ProgrammingError, ValueError):
            raise ConfigurationError(
                "Gunakan DATABASE_URL=postgresql://user:password@host:port/database"
            ) from None
        object.__setattr__(self, "database_url", url)

    @classmethod
    def from_env(cls, env_file: str | Path = ".env") -> "Settings":
        load_dotenv(env_file, override=False)
        database_url = os.getenv("DATABASE_URL", "").strip()
        if not database_url:
            raise ConfigurationError("DATABASE_URL belum diatur. Salin .env.example ke .env.")
        return cls(
            database_url=database_url,
            app_name=os.getenv("APP_NAME", cls.app_name),
        )
