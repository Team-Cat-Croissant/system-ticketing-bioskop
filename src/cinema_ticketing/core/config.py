"""Konfigurasi dibaca saat startup, bukan saat module diimpor."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from cinema_ticketing.core.exceptions import ConfigurationError


@dataclass(frozen=True)
class Settings:
    database_url: str
    app_name: str = "Cinema Ticketing Management System"
    sql_echo: bool = False

    def __post_init__(self) -> None:
        try:
            url = make_url(self.database_url)
        except ArgumentError:
            raise ConfigurationError("DATABASE_URL tidak valid.") from None
        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ConfigurationError(
                "Gunakan DATABASE_URL=postgresql+psycopg://user:password@host:port/database"
            )

    @classmethod
    def from_env(cls, env_file: str | Path = ".env") -> "Settings":
        load_dotenv(env_file, override=False)
        database_url = os.getenv("DATABASE_URL", "").strip()
        if not database_url:
            raise ConfigurationError("DATABASE_URL belum diatur. Salin .env.example ke .env.")
        sql_echo = os.getenv("SQL_ECHO", "false").strip().lower()
        if sql_echo not in {"true", "false", "1", "0"}:
            raise ConfigurationError("SQL_ECHO harus true, false, 1, atau 0.")
        return cls(
            database_url=database_url,
            app_name=os.getenv("APP_NAME", cls.app_name),
            sql_echo=sql_echo in {"true", "1"},
        )
