from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.core.context import Role

# No control characters: PostgreSQL refuses NUL, and a name is one line anyway.
TeamName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[^\x00-\x1f\x7f]+$"
    ),
]
# Ownership does not move, so "owner" is never something a request can ask for.
AssignableRole = Annotated[Role, Field(json_schema_extra={"enum": ["admin", "member", "viewer"]})]


class TeamIn(BaseModel):
    name: TeamName


class MemberOut(BaseModel):
    user_id: UUID
    first_name: str | None
    last_name: str | None
    username: str | None
    role: Role


class MembersOut(BaseModel):
    items: list[MemberOut]
    limit: int


class MemberPatch(BaseModel):
    role: AssignableRole


class TeamInviteIn(BaseModel):
    role: AssignableRole = Role.member


class TeamInviteOut(BaseModel):
    id: UUID
    role: Role
    expires_at: datetime


class TeamInviteCreatedOut(TeamInviteOut):
    # Shown once: the server keeps only a hash of the token.
    link: str


class InviteTokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=64)


class InvitePreviewOut(BaseModel):
    workspace_name: str
    role: Role
    inviter_name: str | None
    already_member: bool
