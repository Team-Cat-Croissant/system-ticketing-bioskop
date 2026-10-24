import pytest

from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import ConfigurationError


def test_settings_from_environment(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:password@localhost/cinema")
    monkeypatch.setenv("SQL_ECHO", "true")
    settings = Settings.from_env(tmp_path / "missing.env")
    assert settings.sql_echo is True


def test_missing_url(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ConfigurationError, match="DATABASE_URL"):
        Settings.from_env(tmp_path / "missing.env")


@pytest.mark.parametrize("url", ["invalid", "sqlite:///cinema.db", "postgresql://user@host/cinema"])
def test_reject_non_psycopg_url(url: str) -> None:
    with pytest.raises(ConfigurationError):
        Settings(database_url=url)


def test_invalid_boolean(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@localhost/cinema")
    monkeypatch.setenv("SQL_ECHO", "maybe")
    with pytest.raises(ConfigurationError, match="SQL_ECHO"):
        Settings.from_env(tmp_path / "missing.env")
