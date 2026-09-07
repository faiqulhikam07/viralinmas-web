"""add payment bot runtime state

Revision ID: 44e43b77a691
Revises: df51916e1eac
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '44e43b77a691'
down_revision: Union[str, Sequence[str], None] = 'df51916e1eac'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payment_settings",
        sa.Column(
            "main_caption",
            sa.Text(),
            nullable=True,
        ),
    )

    op.create_table(
        "payment_bot_admins",
        sa.Column(
            "id",
            sa.BigInteger(),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column(
            "nama",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "vs_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text(
                "false"
            ),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=False,
            server_default=sa.text(
                "now()"
            ),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=False,
            server_default=sa.text(
                "now()"
            ),
        ),
    )

    op.create_table(
        "payment_runtime_state",
        sa.Column(
            "namespace",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "item_key",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "data",
            postgresql.JSONB(),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=False,
            server_default=sa.text(
                "now()"
            ),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=False,
            server_default=sa.text(
                "now()"
            ),
        ),
        sa.PrimaryKeyConstraint(
            "namespace",
            "item_key",
            name=(
                "pk_payment_runtime_state"
            ),
        ),
    )

    op.create_index(
        "ix_payment_runtime_state_namespace_status",
        "payment_runtime_state",
        [
            "namespace",
            "status",
        ],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_payment_runtime_state_namespace_status",
        table_name=(
            "payment_runtime_state"
        ),
    )

    op.drop_table(
        "payment_runtime_state"
    )

    op.drop_table(
        "payment_bot_admins"
    )

    op.drop_column(
        "payment_settings",
        "main_caption",
    )
