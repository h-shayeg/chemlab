from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.billing.models import EntitlementOverride, PlanFeature, Subscription


async def plan_features(session: AsyncSession, plan_code: str) -> dict[str, Any]:
    stmt = select(PlanFeature.feature_key, PlanFeature.value).where(
        PlanFeature.plan_code == plan_code
    )
    return {key: value for key, value in await session.execute(stmt)}


async def active_plan(session: AsyncSession, workspace_id: UUID) -> str | None:
    stmt = select(Subscription.plan_code).where(
        Subscription.workspace_id == workspace_id,
        Subscription.status == "active",
        Subscription.starts_at <= func.now(),
        Subscription.ends_at > func.now(),
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def overrides(session: AsyncSession, workspace_id: UUID) -> dict[str, Any]:
    stmt = select(EntitlementOverride.feature_key, EntitlementOverride.value).where(
        EntitlementOverride.workspace_id == workspace_id,
        or_(
            EntitlementOverride.expires_at.is_(None),
            EntitlementOverride.expires_at > func.now(),
        ),
    )
    return {key: value for key, value in await session.execute(stmt)}


async def upsert_override(
    session: AsyncSession,
    workspace_id: UUID,
    feature_key: str,
    value: Any,
    *,
    expires_at: datetime | None,
    reason: str,
    created_by: UUID | None,
) -> None:
    fields = {
        "value": value,
        "expires_at": expires_at,
        "reason": reason,
        "created_by": created_by,
    }
    await session.execute(
        insert(EntitlementOverride)
        .values(workspace_id=workspace_id, feature_key=feature_key, **fields)
        .on_conflict_do_update(
            index_elements=[EntitlementOverride.workspace_id, EntitlementOverride.feature_key],
            set_=fields,
        )
    )


async def delete_override(session: AsyncSession, workspace_id: UUID, feature_key: str) -> None:
    await session.execute(
        delete(EntitlementOverride).where(
            EntitlementOverride.workspace_id == workspace_id,
            EntitlementOverride.feature_key == feature_key,
        )
    )


async def set_plan_feature(
    session: AsyncSession, plan_code: str, feature_key: str, value: Any
) -> None:
    stmt = insert(PlanFeature).values(plan_code=plan_code, feature_key=feature_key, value=value)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[PlanFeature.plan_code, PlanFeature.feature_key],
            set_={"value": stmt.excluded.value},
        )
    )
