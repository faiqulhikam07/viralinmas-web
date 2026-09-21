"""create customer sessions

Revision ID: 7c1d9e4a2b6f
Revises: 2f4a6c8e0b1d
Create Date: 2026-09-21
"""

from typing import Union

from alembic import op
import sqlalchemy as sa


revision: str = "7c1d9e4a2b6f"
down_revision: Union[str, None] = "2f4a6c8e0b1d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customer_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_customer_sessions_customer_id",
        "customer_sessions",
        ["customer_id"],
        unique=False,
    )
    op.create_index(
        "ix_customer_sessions_expires_at",
        "customer_sessions",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_customer_sessions_token_hash",
        "customer_sessions",
        ["token_hash"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_customer_sessions_token_hash", table_name="customer_sessions")
    op.drop_index("ix_customer_sessions_expires_at", table_name="customer_sessions")
    op.drop_index("ix_customer_sessions_customer_id", table_name="customer_sessions")
    op.drop_table("customer_sessions")
