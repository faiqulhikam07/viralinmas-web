"""add promo lifecycle state

Revision ID: b04f1a2c3d4e
Revises: 8e2f91c6b4a0
Create Date: 2026-09-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b04f1a2c3d4e"
down_revision: Union[str, None] = "8e2f91c6b4a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "promos",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("promos", "is_active")
