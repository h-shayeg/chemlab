import pytest

from app.core.config import get_settings
from app.core.uow import UnitOfWork
from app.modules.workspaces import service
from app.modules.workspaces.models import User
from app.modules.workspaces.schemas import TelegramUserIn
from tests.integration.conftest import ApiEnv

URL = "/api/v1/me/invite"


@pytest.fixture(autouse=True)
def _bot_username(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "@TestLabBot")


async def _ref_code(api: ApiEnv) -> str:
    user = await api._session.get(User, api.a_user_id)
    assert user is not None
    return user.ref_code


def api_uow(api: ApiEnv) -> UnitOfWork:
    return UnitOfWork(api._session)


async def test_link_and_zero_count(api: ApiEnv) -> None:
    response = await api.client.get(URL, headers=api.a_headers)

    assert response.status_code == 200
    assert response.json() == {
        "link": f"https://t.me/TestLabBot?start=ref_{await _ref_code(api)}",
        "invited_count": 0,
    }


async def test_counts_only_my_invitees(api: ApiEnv) -> None:
    uow = api_uow(api)
    code = await _ref_code(api)
    for telegram_id in (930001, 930002):
        await service.sign_in(uow, TelegramUserIn(telegram_id=telegram_id), code)
    other = await api._session.get(User, api.b_user_id)
    assert other is not None
    await service.sign_in(uow, TelegramUserIn(telegram_id=930003), other.ref_code)

    mine = await api.client.get(URL, headers=api.a_headers)
    theirs = await api.client.get(URL, headers=api.b_headers)

    assert mine.json()["invited_count"] == 2
    assert theirs.json()["invited_count"] == 1


async def test_requires_sign_in(api: ApiEnv) -> None:
    response = await api.client.get(URL)

    assert response.status_code == 401


async def test_missing_username_is_an_error_not_a_broken_link(
    api: ApiEnv,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "  ")

    response = await api.client.get(URL, headers=api.a_headers)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "NOT_CONFIGURED"
