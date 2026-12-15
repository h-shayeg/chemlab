import time
from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.core.errors import Unauthorized
from app.core.security import CurrentUser, create_access_token, decode_access_token


def test_jwt_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", "a" * 32)
    user_id = uuid4()
    token, expires_in = create_access_token(user_id=user_id, telegram_id=12345)
    assert expires_in == get_settings().jwt_ttl_minutes * 60
    assert decode_access_token(token) == CurrentUser(user_id=user_id, telegram_id=12345)


def test_expired_token_raises_unauthorized(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", "a" * 32)
    token, _ = create_access_token(
        user_id=uuid4(),
        telegram_id=12345,
        now=int(time.time()) - 7200,
    )
    with pytest.raises(Unauthorized):
        decode_access_token(token)


def test_wrong_secret_raises_unauthorized(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", "a" * 32)
    token, _ = create_access_token(user_id=uuid4(), telegram_id=12345)
    monkeypatch.setattr(get_settings(), "jwt_secret", "b" * 32)
    with pytest.raises(Unauthorized):
        decode_access_token(token)
