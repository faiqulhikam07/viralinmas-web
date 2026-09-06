"""create telegram action outbox

Revision ID: 34b9abdc1635
Revises: ba2e748bf9f7
Create Date: 2026-09-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "34b9abdc1635"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "ba2e748bf9f7"

branch_labels: Union[
    str,
    Sequence[str],
    None,
] = None

depends_on: Union[
    str,
    Sequence[str],
    None,
] = None


def upgrade() -> None:
    op.create_table(
        "telegram_actions",

        sa.Column(
            "id",
            sa.BigInteger(),
            primary_key=True,
            autoincrement=True,
            nullable=False,
        ),

        sa.Column(
            "action_type",
            sa.String(
                length=50
            ),
            nullable=False,
        ),

        sa.Column(
            "bot_key",
            sa.String(
                length=100
            ),
            nullable=False,
        ),

        sa.Column(
            "user_id",
            sa.BigInteger(),
            nullable=False,
        ),

        sa.Column(
            "chat_id",
            sa.BigInteger(),
            nullable=True,
        ),

        sa.Column(
            "package_id",
            sa.BigInteger(),
            nullable=True,
        ),

        sa.Column(
            "membership_action",
            sa.String(
                length=20
            ),
            nullable=True,
        ),

        sa.Column(
            "status",
            sa.String(
                length=20
            ),
            nullable=False,
            server_default=(
                "planned"
            ),
        ),

        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "last_error",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "idempotency_key",
            sa.String(
                length=255
            ),
            nullable=False,
        ),

        sa.Column(
            "payload",
            postgresql.JSONB(
                astext_type=sa.Text()
            ),
            nullable=False,
            server_default=sa.text(
                "'{}'::jsonb"
            ),
        ),

        sa.Column(
            "result",
            postgresql.JSONB(
                astext_type=sa.Text()
            ),
            nullable=True,
        ),

        sa.Column(
            "created_by",
            sa.Integer(),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP"
            ),
        ),

        sa.Column(
            "processed_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=True,
        ),

        sa.CheckConstraint(
            """
            status IN (
                'planned',
                'processing',
                'completed',
                'failed',
                'cancelled'
            )
            """,
            name=(
                "ck_telegram_actions_status"
            ),
        ),

        sa.CheckConstraint(
            """
            membership_action IS NULL
            OR membership_action IN (
                'revoke',
                'restore'
            )
            """,
            name=(
                "ck_telegram_actions_membership_action"
            ),
        ),

        sa.CheckConstraint(
            "attempt_count >= 0",
            name=(
                "ck_telegram_actions_attempt_count"
            ),
        ),

        sa.UniqueConstraint(
            "idempotency_key",
            name=(
                "uq_telegram_actions_idempotency_key"
            ),
        ),
    )

    op.create_index(
        "ix_telegram_actions_status_created",
        "telegram_actions",
        [
            "status",
            "created_at",
        ],
        unique=False,
    )

    op.create_index(
        "ix_telegram_actions_bot_status",
        "telegram_actions",
        [
            "bot_key",
            "status",
        ],
        unique=False,
    )

    op.create_index(
        "ix_telegram_actions_user_package",
        "telegram_actions",
        [
            "user_id",
            "package_id",
        ],
        unique=False,
    )

    op.create_index(
        "ix_telegram_actions_membership_action",
        "telegram_actions",
        [
            "membership_action",
            "created_at",
        ],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_telegram_actions_membership_action",
        table_name="telegram_actions",
    )

    op.drop_index(
        "ix_telegram_actions_user_package",
        table_name="telegram_actions",
    )

    op.drop_index(
        "ix_telegram_actions_bot_status",
        table_name="telegram_actions",
    )

    op.drop_index(
        "ix_telegram_actions_status_created",
        table_name="telegram_actions",
    )

    op.drop_table(
        "telegram_actions"
    )