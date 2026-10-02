"""backfill complete admin read permissions

Revision ID: 4d5e6f708192
Revises: 3c4d5e6f7081
Create Date: 2026-10-03 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4d5e6f708192"
down_revision: Union[str, None] = "3c4d5e6f7081"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NEW_READ_PERMISSIONS = (
    "dashboard.read",
    "analytics.read",
    "operations.read",
    "payment.read",
    "commerce.read",
    "catalog.read",
    "bot_definitions.read",
    "bot_instances.read",
    "support.read",
    "transactions.read",
)


def upgrade() -> None:
    for permission in NEW_READ_PERMISSIONS:
        op.execute(
            sa.text(
                """
                INSERT INTO admin_permissions (admin_user_id, permission)
                SELECT id, :permission
                FROM admin_users
                WHERE role = 'ADMIN'
                ON CONFLICT (admin_user_id, permission) DO NOTHING
                """
            ).bindparams(permission=permission)
        )


def downgrade() -> None:
    op.execute(
        sa.text(
            """
            DELETE FROM admin_permissions
            WHERE permission IN (
                'dashboard.read',
                'analytics.read',
                'operations.read',
                'payment.read',
                'commerce.read',
                'catalog.read',
                'bot_definitions.read',
                'bot_instances.read',
                'support.read',
                'transactions.read'
            )
            """
        )
    )
