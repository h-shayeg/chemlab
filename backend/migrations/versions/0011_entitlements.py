"""Plans, entitlements, app settings and feature flags.

Revision ID: 0011
Revises: 0010
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MIB = 1024**2
GIB = 1024**3

# A key a paid plan does not list falls back to the free value. Not listed on
# purpose, because they are not decided yet: tokens.monthly_grant for pro and
# team, members.max for team.
FEATURES: dict[str, dict[str, int | bool]] = {
    "free": {
        "storage.quota_bytes": 500 * MIB,
        "channel_gate.required": True,
        "members.max": 1,
        "tokens.monthly_grant": 0,
        "chart_studio.enabled": True,
        "report.enabled": True,
    },
    "pro": {
        "storage.quota_bytes": 20 * GIB,
        "channel_gate.required": False,
        "members.max": 1,
        "chart_studio.enabled": True,
        "report.enabled": True,
    },
    "team": {
        "storage.quota_bytes": 100 * GIB,
        "channel_gate.required": False,
        "chart_studio.enabled": True,
        "report.enabled": True,
    },
}


def _timestamp(name: str) -> sa.Column[sa.DateTime]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    plans = op.create_table(
        "plans",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name_fa", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("code", name="pk_plans"),
    )
    plan_features = op.create_table(
        "plan_features",
        sa.Column("plan_code", sa.Text(), nullable=False),
        sa.Column("feature_key", sa.Text(), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["plan_code"],
            ["plans.code"],
            name="fk_plan_features_plan_code_plans",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("plan_code", "feature_key", name="pk_plan_features"),
    )
    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("plan_code", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        _timestamp("created_at"),
        sa.CheckConstraint(
            "status IN ('active','expired','canceled')", name="ck_subscriptions_status"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_subscriptions_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_code"], ["plans.code"], name="fk_subscriptions_plan_code_plans"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_subscriptions"),
    )
    op.create_index("ix_subscriptions_workspace_id", "subscriptions", ["workspace_id"])
    op.create_index("ix_subscriptions_status_ends_at", "subscriptions", ["status", "ends_at"])
    op.create_index(
        "uq_subscriptions_active_workspace",
        "subscriptions",
        ["workspace_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_table(
        "entitlement_overrides",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("feature_key", sa.Text(), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_entitlement_overrides_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_entitlement_overrides_created_by_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("workspace_id", "feature_key", name="pk_entitlement_overrides"),
    )
    app_settings = op.create_table(
        "app_settings",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        _timestamp("updated_at"),
        sa.PrimaryKeyConstraint("key", name="pk_app_settings"),
    )
    op.create_table(
        "feature_flags",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "rules", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        _timestamp("updated_at"),
        sa.PrimaryKeyConstraint("key", name="pk_feature_flags"),
    )

    op.bulk_insert(
        plans,
        [
            {"code": "free", "name_fa": "رایگان"},
            {"code": "pro", "name_fa": "حرفه‌ای"},
            {"code": "team", "name_fa": "تیمی"},
        ],
    )
    op.bulk_insert(
        plan_features,
        [
            {"plan_code": plan, "feature_key": key, "value": value}
            for plan, features in FEATURES.items()
            for key, value in features.items()
        ],
    )
    op.bulk_insert(app_settings, [{"key": "gift.signup_tokens", "value": 30}])


def downgrade() -> None:
    op.drop_table("feature_flags")
    op.drop_table("app_settings")
    op.drop_table("entitlement_overrides")
    op.drop_table("subscriptions")
    op.drop_table("plan_features")
    op.drop_table("plans")
