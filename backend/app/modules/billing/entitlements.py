"""What a workspace is allowed to do.

A value comes from an unexpired override, else the plan of the active
subscription, else the free plan. Code asks for a feature, never for a plan name,
so a limit is changed by editing rows, not code.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any
from uuid import UUID

from app.core import cache
from app.core.errors import BadRequest, FeatureNotAvailable
from app.core.uow import UnitOfWork
from app.modules.billing import repository

FREE_PLAN = "free"

STORAGE_QUOTA_BYTES = "storage.quota_bytes"
CHANNEL_GATE_REQUIRED = "channel_gate.required"
MEMBERS_MAX = "members.max"
TOKENS_MONTHLY_GRANT = "tokens.monthly_grant"
CHART_STUDIO_ENABLED = "chart_studio.enabled"
REPORT_ENABLED = "report.enabled"


@dataclass(frozen=True)
class Entitlements:
    values: dict[str, Any]

    def get_int(self, key: str) -> int:
        value = self.values.get(key)
        return value if type(value) is int else 0

    def get_bool(self, key: str, default: bool = False) -> bool:
        value = self.values.get(key)
        return value if type(value) is bool else default

    def require(self, key: str) -> None:
        if not self.get_bool(key):
            raise FeatureNotAvailable(extra={"feature": key})


def _cache_key(workspace_id: UUID) -> str:
    return f"ent:{workspace_id}"


async def load(uow: UnitOfWork, workspace_id: UUID) -> Entitlements:
    cached = await cache.read(_cache_key(workspace_id))
    if cached is not None:
        return Entitlements(json.loads(cached))
    values = await repository.plan_features(uow.session, FREE_PLAN)
    plan = await repository.active_plan(uow.session, workspace_id)
    if plan is not None and plan != FREE_PLAN:
        values.update(await repository.plan_features(uow.session, plan))
    values.update(await repository.overrides(uow.session, workspace_id))
    await cache.write(_cache_key(workspace_id), json.dumps(values))
    return Entitlements(values)


def invalidate(uow: UnitOfWork, workspace_id: UUID) -> None:
    """Call after changing a workspace's subscription or overrides."""
    uow.after_commit(partial(cache.drop, _cache_key(workspace_id)))


async def set_override(
    uow: UnitOfWork,
    workspace_id: UUID,
    feature_key: str,
    value: int | bool,
    *,
    reason: str,
    expires_at: datetime | None = None,
    created_by: UUID | None = None,
) -> None:
    # The free plan lists every feature, so it also says what type each one takes.
    default = (await repository.plan_features(uow.session, FREE_PLAN)).get(feature_key)
    if type(value) is not type(default) or value < 0:
        raise BadRequest("Unknown feature or wrong kind of value")
    await repository.upsert_override(
        uow.session,
        workspace_id,
        feature_key,
        value,
        expires_at=expires_at,
        reason=reason,
        created_by=created_by,
    )
    invalidate(uow, workspace_id)


async def remove_override(uow: UnitOfWork, workspace_id: UUID, feature_key: str) -> None:
    await repository.delete_override(uow.session, workspace_id, feature_key)
    invalidate(uow, workspace_id)


async def defaults(uow: UnitOfWork) -> Entitlements:
    """What a workspace gets without a plan or override of its own. Not cached."""
    return Entitlements(await repository.plan_features(uow.session, FREE_PLAN))


async def set_default(uow: UnitOfWork, feature_key: str, value: int | bool) -> None:
    """Change the free plan. Other workspaces' caches catch up within a minute."""
    default = (await repository.plan_features(uow.session, FREE_PLAN)).get(feature_key)
    if type(value) is not type(default) or value < 0:
        raise BadRequest("Unknown feature or wrong kind of value")
    await repository.set_plan_feature(uow.session, FREE_PLAN, feature_key, value)


async def overrides(uow: UnitOfWork, workspace_id: UUID) -> Entitlements:
    """Only the workspace's own unexpired values."""
    return Entitlements(await repository.overrides(uow.session, workspace_id))
