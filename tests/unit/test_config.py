import pytest

from cinema_ticketing.core.config import Settings
from cinema_ticketing.core.exceptions import ConfigurationError


def test_settings_from_environment(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:password@localhost/cinema")
    settings = Settings.from_env(tmp_path / "missing.env")
    assert settings.database_url == "postgresql://user:password@localhost/cinema"


def test_missing_url(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ConfigurationError, match="DATABASE_URL"):
        Settings.from_env(tmp_path / "missing.env")


@pytest.mark.parametrize(
    "url",
    [
        "invalid",
        "sqlite:///cinema.db",
        "postgresql://user@localhost",
        "postgresql://user@localhost:invalid/cinema",
    ],
)
def test_invalid_url(url: str) -> None:
    with pytest.raises(ConfigurationError):
        Settings(database_url=url)


def test_legacy_url_is_normalized() -> None:
    settings = Settings(database_url="postgresql+psycopg://user@localhost/cinema")
    assert settings.database_url == "postgresql://user@localhost/cinema"
