"""admin invitation lifecycle status

Revision ID: 6f708192a3b4
Revises: 5e6f708192a3
Create Date: 2026-10-03 05:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6f708192a3b4"
down_revision: Union[str, None] = "5e6f708192a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "admin_users",
        sa.Column("admin_status", sa.String(length=16), nullable=True),
    )
    op.execute("UPDATE admin_users SET admin_status = 'ACTIVE' WHERE admin_status IS NULL")
    with op.batch_alter_table("admin_users") as batch:
        batch.alter_column("admin_status", existing_type=sa.String(length=16), nullable=False)


def downgrade() -> None:
    op.drop_column("admin_users", "admin_status")
