"""add granular admin permissions

Revision ID: 2b3c4d5e6f70
Revises: 1a2b3c4d5e6f
Create Date: 2026-10-02 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2b3c4d5e6f70"
down_revision: Union[str, None] = "1a2b3c4d5e6f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_permissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_user_id", sa.Integer(), nullable=False),
        sa.Column("permission", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["admin_user_id"],
            ["admin_users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "admin_user_id",
            "permission",
            name="uq_admin_permissions_admin_permission",
        ),
    )
    op.create_index(
        op.f("ix_admin_permissions_admin_user_id"),
        "admin_permissions",
        ["admin_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_admin_permissions_permission"),
        "admin_permissions",
        ["permission"],
        unique=False,
    )

    # Backfill the two pilot read grants for existing ADMIN accounts so this
    # additive rollout does not unexpectedly remove access they already had.
    op.execute(
        sa.text(
            """
            INSERT INTO admin_permissions (admin_user_id, permission)
            SELECT id, 'audit.read' FROM admin_users WHERE role = 'ADMIN'
            UNION ALL
            SELECT id, 'bots.read' FROM admin_users WHERE role = 'ADMIN'
            """
        )
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_admin_permissions_permission"),
        table_name="admin_permissions",
    )
    op.drop_index(
        op.f("ix_admin_permissions_admin_user_id"),
        table_name="admin_permissions",
    )
    op.drop_table("admin_permissions")
