import pytest

from app.core.context import Role, WorkspaceCtx
from app.core.errors import Forbidden
from app.core.ids import new_id

_RANK: dict[Role, int] = {
    Role.viewer: 1,
    Role.member: 2,
    Role.admin: 3,
    Role.owner: 4,
}

_CASES: list[tuple[Role, Role, bool]] = [
    (role, min_role, _RANK[role] >= _RANK[min_role]) for role in Role for min_role in Role
]


@pytest.mark.parametrize(("role", "min_role", "allowed"), _CASES)
def test_workspace_ctx_require(role: Role, min_role: Role, allowed: bool) -> None:
    ctx = WorkspaceCtx(workspace_id=new_id(), user_id=new_id(), role=role)
    if allowed:
        ctx.require(min_role)
    else:
        with pytest.raises(Forbidden, match=f"Requires {min_role.value} role"):
            ctx.require(min_role)
