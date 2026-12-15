import pytest
from sqlalchemy import update

from app.core.context import Role
from app.core.errors import Forbidden, NotFound
from app.core.uow import UnitOfWork
from app.modules.workspaces import service
from app.modules.workspaces.models import User
from app.modules.workspaces.schemas import TelegramUserIn


@pytest.mark.asyncio
async def test_first_sign_in_creates_user_and_personal_workspace(uow: UnitOfWork) -> None:
    result = await service.sign_in(
        uow,
        TelegramUserIn(
            telegram_id=1001,
            username="alice",
            first_name="Alice",
            last_name="Chem",
            language_code="fa",
        ),
    )

    assert result.user.telegram_id == 1001
    assert result.user.username == "alice"
    assert result.user.first_name == "Alice"
    assert result.user.is_platform_admin is False
    assert len(result.workspaces) == 1
    ws = result.workspaces[0]
    assert ws.name == service.PERSONAL_WORKSPACE_NAME
    assert ws.kind == "personal"
    assert ws.role == Role.owner


@pytest.mark.asyncio
async def test_second_sign_in_updates_user_without_duplicate_workspace(
    uow: UnitOfWork,
) -> None:
    first = await service.sign_in(
        uow,
        TelegramUserIn(telegram_id=1002, username="old_user", first_name="Bob"),
    )
    second = await service.sign_in(
        uow,
        TelegramUserIn(telegram_id=1002, username="new_user", first_name="Bobby"),
    )

    assert second.user.id == first.user.id
    assert second.user.username == "new_user"
    assert second.user.first_name == "Bobby"
    assert len(second.workspaces) == 1
    assert second.workspaces[0].id == first.workspaces[0].id


@pytest.mark.asyncio
async def test_blocked_user_sign_in_raises_forbidden(uow: UnitOfWork) -> None:
    first = await service.sign_in(
        uow,
        TelegramUserIn(telegram_id=1003, username="blocked_user", first_name="Eve"),
    )
    await uow.session.execute(update(User).where(User.id == first.user.id).values(is_blocked=True))

    with pytest.raises(Forbidden, match="User is blocked"):
        await service.sign_in(
            uow,
            TelegramUserIn(telegram_id=1003, username="blocked_user", first_name="Eve"),
        )


@pytest.mark.asyncio
async def test_load_ctx_returns_owner_and_hides_from_stranger(uow: UnitOfWork) -> None:
    owner = await service.sign_in(
        uow,
        TelegramUserIn(telegram_id=1004, username="owner_user", first_name="Owner"),
    )
    stranger = await service.sign_in(
        uow,
        TelegramUserIn(telegram_id=1005, username="stranger_user", first_name="Stranger"),
    )
    workspace_id = owner.workspaces[0].id

    ctx = await service.load_ctx(uow, workspace_id, owner.user.id)
    assert ctx.workspace_id == workspace_id
    assert ctx.user_id == owner.user.id
    assert ctx.role == Role.owner

    with pytest.raises(NotFound, match="Workspace not found"):
        await service.load_ctx(uow, workspace_id, stranger.user.id)
