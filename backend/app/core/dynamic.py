"""Values that change without a deploy: app_settings and feature_flags.

Reads are cached for a minute. The setters clear the cache once the change is
committed; a row edited directly in the database is picked up within that minute.
"""

import json
from datetime import datetime
from functools import partial
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Mapped, mapped_column

from app.core import cache
from app.core.db import Base
from app.core.uow import UnitOfWork


class _UpdatedAt:
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class AppSetting(_UpdatedAt, Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)


class FeatureFlag(_UpdatedAt, Base):
    __tablename__ = "feature_flags"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    # {"allow_user_ids": [...]}: users who get the feature while it is off for everyone else.
    rules: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


def _setting_key(key: str) -> str:
    return f"setting:{key}"


def _flag_key(key: str) -> str:
    return f"flag:{key}"


async def get_setting(uow: UnitOfWork, key: str, default: Any = None) -> Any:
    cached = await cache.read(_setting_key(key))
    if cached is not None:
        found = json.loads(cached)
    else:
        row = await uow.session.get(AppSetting, key, populate_existing=True)
        found = None if row is None else [row.value]
        await cache.write(_setting_key(key), json.dumps(found))
    return default if found is None else found[0]


async def set_setting(uow: UnitOfWork, key: str, value: Any) -> None:
    stmt = insert(AppSetting).values(key=key, value=value)
    await uow.session.execute(
        stmt.on_conflict_do_update(
            index_elements=[AppSetting.key],
            set_={"value": stmt.excluded.value, "updated_at": func.now()},
        )
    )
    uow.after_commit(partial(cache.drop, _setting_key(key)))


async def is_enabled(uow: UnitOfWork, key: str, user_id: UUID | None = None) -> bool:
    """False for a flag that does not exist."""
    cached = await cache.read(_flag_key(key))
    if cached is not None:
        flag = json.loads(cached)
    else:
        row = await uow.session.get(FeatureFlag, key, populate_existing=True)
        flag = (
            {"enabled": False, "allow": []}
            if row is None
            else {"enabled": row.enabled, "allow": row.rules.get("allow_user_ids", [])}
        )
        await cache.write(_flag_key(key), json.dumps(flag))
    return bool(flag["enabled"]) or (user_id is not None and str(user_id) in flag["allow"])


async def set_flag(
    uow: UnitOfWork, key: str, *, enabled: bool, allow_user_ids: list[UUID] | None = None
) -> None:
    rules = {"allow_user_ids": [str(user_id) for user_id in allow_user_ids or []]}
    stmt = insert(FeatureFlag).values(key=key, enabled=enabled, rules=rules)
    await uow.session.execute(
        stmt.on_conflict_do_update(
            index_elements=[FeatureFlag.key],
            set_={
                "enabled": stmt.excluded.enabled,
                "rules": stmt.excluded.rules,
                "updated_at": func.now(),
            },
        )
    )
    uow.after_commit(partial(cache.drop, _flag_key(key)))
