from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from app.core.errors import Forbidden


class Role(StrEnum):
    owner = "owner"
    admin = "admin"
    member = "member"
    viewer = "viewer"


_ROLE_RANK: dict[Role, int] = {
    Role.viewer: 1,
    Role.member: 2,
    Role.admin: 3,
    Role.owner: 4,
}


@dataclass(frozen=True)
class WorkspaceCtx:
    workspace_id: UUID
    user_id: UUID
    role: Role

    def require(self, min_role: Role) -> None:
        if _ROLE_RANK[self.role] < _ROLE_RANK[min_role]:
            raise Forbidden(f"Requires {min_role.value} role")
