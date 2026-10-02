"""backfill customers read permission

Revision ID: 3c4d5e6f7081
Revises: 2b3c4d5e6f70
Create Date: 2026-10-03 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "3c4d5e6f7081"
down_revision: Union[str, None] = "2b3c4d5e6f70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Preserve the read access existing ADMIN accounts had before this surface
    # became permission-gated. New ADMIN accounts receive this grant through
    # BASELINE_ADMIN_PERMISSIONS at creation time.
    op.execute(
        sa.text(
            """
            INSERT INTO admin_permissions (admin_user_id, permission)
            SELECT id, 'customers.read'
            FROM admin_users
            WHERE role = 'ADMIN'
            """
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM admin_permissions WHERE permission = 'customers.read'"
        )
    )
