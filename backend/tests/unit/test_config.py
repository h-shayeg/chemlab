import pytest

from app.core.config import Settings


def test_dev_fallback_secret_is_same_for_every_settings_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    first = Settings(app_env="dev")
    second = Settings(app_env="dev")
    assert first.jwt_secret
    assert first.jwt_secret == second.jwt_secret


def test_explicit_secret_wins_over_fallback() -> None:
    expected = "s" * 32
    settings = Settings(app_env="dev", jwt_secret=expected)
    assert settings.jwt_secret == expected
