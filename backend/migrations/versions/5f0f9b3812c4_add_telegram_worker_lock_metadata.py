"""add telegram worker lock metadata

Revision ID: 5f0f9b3812c4
Revises: 34b9abdc1635
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5f0f9b3812c4"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "34b9abdc1635"

branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "telegram_actions",
        sa.Column(
            "locked_by",
            sa.String(100),
            nullable=True,
        ),
    )

    op.add_column(
        "telegram_actions",
        sa.Column(
            "locked_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=True,
        ),
    )

    op.add_column(
        "telegram_actions",
        sa.Column(
            "next_attempt_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=True,
        ),
    )

    op.create_index(
        "ix_telegram_actions_claim",
        "telegram_actions",
        [
            "status",
            "next_attempt_at",
            "id",
        ],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_telegram_actions_claim",
        table_name="telegram_actions",
    )

    op.drop_column(
        "telegram_actions",
        "next_attempt_at",
    )

    op.drop_column(
        "telegram_actions",
        "locked_at",
    )

    op.drop_column(
        "telegram_actions",
        "locked_by",
    )