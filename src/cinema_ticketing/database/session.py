from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from cinema_ticketing.core.config import Settings
from cinema_ticketing.database import models  # noqa: F401 -- register all ORM mappings


class Database:
    """Satu engine per aplikasi; satu session per operasi service."""

    def __init__(self, settings: Settings) -> None:
        self.engine: Engine = create_engine(
            settings.database_url,
            echo=settings.sql_echo,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
        )
        self.session_factory = sessionmaker(self.engine, expire_on_commit=False)

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        """Commit saat sukses, rollback dan close otomatis saat exception."""
        with self.session_factory.begin() as session:
            yield session

    def check_connection(self) -> None:
        with self.engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    def close(self) -> None:
        self.engine.dispose()
