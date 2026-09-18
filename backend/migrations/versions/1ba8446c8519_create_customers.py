"""create customers

Revision ID: 1ba8446c8519
Revises: f3a7c9e1b5d2
Create Date: 2026-09-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "1ba8446c8519"
down_revision: Union[str, Sequence[str], None] = "f3a7c9e1b5d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
        sa.Column("telegram_username", sa.String(length=64), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    # Uniqueness enforced by the unique index below (repo convention per
    # 019c24190698: no redundant standalone unique constraint).
    op.create_index(op.f("ix_customers_telegram_user_id"), "customers", ["telegram_user_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_customers_telegram_user_id"), table_name="customers")
    op.drop_table("customers")
