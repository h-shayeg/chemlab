"""Add users.ref_code and users.referred_by_user_id.

Revision ID: 0007
Revises: 0006
Create Date: 2027-01-01 00:00:00.000000
"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz"


def upgrade() -> None:
    op.add_column("users", sa.Column("ref_code", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("referred_by_user_id", sa.Uuid(), nullable=True))

    # Users who signed up before this migration need a code too.
    conn = op.get_bind()
    for (user_id,) in conn.execute(sa.text("SELECT id FROM users")).fetchall():
        conn.execute(
            sa.text("UPDATE users SET ref_code = :code WHERE id = :id"),
            {"code": "".join(secrets.choice(ALPHABET) for _ in range(10)), "id": user_id},
        )

    op.alter_column("users", "ref_code", nullable=False)
    op.create_unique_constraint("uq_users_ref_code", "users", ["ref_code"])
    op.create_foreign_key(
        "fk_users_referred_by_user_id_users",
        "users",
        "users",
        ["referred_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_users_not_self_referred",
        "users",
        "referred_by_user_id <> id",
    )
    op.create_index("ix_users_referred_by_user_id", "users", ["referred_by_user_id"])


def downgrade() -> None:
    op.drop_index("ix_users_referred_by_user_id", table_name="users")
    op.drop_constraint("ck_users_not_self_referred", "users", type_="check")
    op.drop_constraint("fk_users_referred_by_user_id_users", "users", type_="foreignkey")
    op.drop_constraint("uq_users_ref_code", "users", type_="unique")
    op.drop_column("users", "referred_by_user_id")
    op.drop_column("users", "ref_code")
