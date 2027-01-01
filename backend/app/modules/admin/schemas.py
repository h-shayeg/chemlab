from pydantic import BaseModel, Field

from app.modules.workspaces.schemas import UserSummary, UserWorkspace

MAX_STORAGE_QUOTA_BYTES = 10 * 1024**4


class StatsOut(BaseModel):
    users: int
    new_users_7d: int
    active_users_7d: int
    blocked_users: int
    teams: int
    projects: int
    samples: int
    runs: int
    storage_used_bytes: int


class AdminWorkspaceOut(UserWorkspace):
    storage_quota_bytes: int
    # The admin's own value for this workspace; null when the default applies.
    storage_quota_override_bytes: int | None
    channel_gate_exempt: bool


class AdminUserOut(BaseModel):
    user: UserSummary
    invited_count: int
    workspaces: list[AdminWorkspaceOut]


class BlockedIn(BaseModel):
    blocked: bool


class WorkspaceLimitsIn(BaseModel):
    """The whole state: what is left out goes back to the default."""

    storage_quota_bytes: int | None = Field(default=None, ge=0, le=MAX_STORAGE_QUOTA_BYTES)
    channel_gate_exempt: bool = False


class AppSettingsIn(BaseModel):
    storage_quota_bytes: int = Field(ge=0, le=MAX_STORAGE_QUOTA_BYTES)
    team_members_max: int = Field(ge=1, le=1000)
    teams_per_user_max: int = Field(ge=0, le=100)
    channel_gate_required: bool


class AppSettingsOut(AppSettingsIn):
    # False when no channel is set up on the server: the lock then does nothing.
    channel_configured: bool
