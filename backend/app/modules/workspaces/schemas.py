from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.context import Role


class TelegramUserIn(BaseModel):
    telegram_id: int
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    language_code: str | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    telegram_id: int
    username: str | None
    first_name: str | None
    is_platform_admin: bool


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    kind: str
    role: Role


class SignInOut(BaseModel):
    user: UserOut
    workspaces: list[WorkspaceOut]


class InviteOut(BaseModel):
    link: str
    invited_count: int


class UserSummary(BaseModel):
    """A user as the platform admin sees one."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    telegram_id: int
    username: str | None
    first_name: str | None
    last_name: str | None
    is_platform_admin: bool
    is_blocked: bool
    created_at: datetime
    last_seen_at: datetime | None


class UserWorkspace(BaseModel):
    id: UUID
    name: str
    kind: str
    role: Role
    storage_used_bytes: int
    member_count: int


class UserTotals(BaseModel):
    users: int
    new_users_7d: int
    active_users_7d: int
    blocked_users: int
    teams: int
    storage_used_bytes: int
