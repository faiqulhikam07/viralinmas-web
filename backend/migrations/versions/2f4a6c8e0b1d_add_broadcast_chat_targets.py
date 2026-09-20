"""add broadcast channel/group targets

Revision ID: 2f4a6c8e0b1d
Revises: 1e2f3a4b5c6d
Create Date: 2026-09-20 10:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "2f4a6c8e0b1d"
down_revision = "1e2f3a4b5c6d"
branch_labels = None
depends_on = None


class BroadcastChatDowngradeBlockedError(RuntimeError):
    pass


def upgrade() -> None:
    op.drop_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        type_="check",
    )
    op.create_check_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        "audience IN ('all_users', 'active_members', 'pending', 'package', 'channel_group')",
    )
    op.add_column(
        "broadcast_jobs",
        sa.Column("target_fingerprint", sa.String(length=64), nullable=True),
    )

    op.add_column(
        "broadcast_job_recipients",
        sa.Column(
            "target_type",
            sa.String(length=10),
            nullable=True,
            server_default=sa.text("'user'"),
        ),
    )
    op.add_column(
        "broadcast_job_recipients",
        sa.Column("chat_id", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "broadcast_job_recipients",
        sa.Column("target_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.execute(
        "UPDATE broadcast_job_recipients SET target_type = 'user' "
        "WHERE target_type IS NULL"
    )
    op.alter_column(
        "broadcast_job_recipients",
        "target_type",
        existing_type=sa.String(length=10),
        nullable=False,
        server_default=sa.text("'user'"),
    )
    op.alter_column(
        "broadcast_job_recipients",
        "user_id",
        existing_type=sa.BigInteger(),
        nullable=True,
    )
    op.create_check_constraint(
        "ck_broadcast_job_recipients_target_type",
        "broadcast_job_recipients",
        "target_type IN ('user', 'chat')",
    )
    op.create_check_constraint(
        "ck_broadcast_job_recipients_exactly_one_target",
        "broadcast_job_recipients",
        "(target_type = 'user' AND user_id IS NOT NULL AND chat_id IS NULL) "
        "OR (target_type = 'chat' AND chat_id IS NOT NULL AND user_id IS NULL)",
    )
    op.create_unique_constraint(
        "uq_broadcast_job_recipient_chat",
        "broadcast_job_recipients",
        ["job_id", "chat_id"],
    )
    op.create_index(
        "ix_broadcast_job_recipients_chat",
        "broadcast_job_recipients",
        ["chat_id"],
        unique=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    incompatible = bind.execute(
        sa.text(
            "SELECT count(*) FROM broadcast_job_recipients "
            "WHERE target_type = 'chat' OR chat_id IS NOT NULL"
        )
    ).scalar_one()
    channel_jobs = bind.execute(
        sa.text(
            "SELECT count(*) FROM broadcast_jobs WHERE audience = 'channel_group'"
        )
    ).scalar_one()
    if incompatible or channel_jobs:
        raise BroadcastChatDowngradeBlockedError(
            "Downgrade 2f4a6c8e0b1d dibatalkan: data channel/group masih ada; "
            "tidak ada data yang dihapus."
        )

    op.drop_index(
        "ix_broadcast_job_recipients_chat",
        table_name="broadcast_job_recipients",
    )
    op.drop_constraint(
        "uq_broadcast_job_recipient_chat",
        "broadcast_job_recipients",
        type_="unique",
    )
    op.drop_constraint(
        "ck_broadcast_job_recipients_exactly_one_target",
        "broadcast_job_recipients",
        type_="check",
    )
    op.drop_constraint(
        "ck_broadcast_job_recipients_target_type",
        "broadcast_job_recipients",
        type_="check",
    )
    op.alter_column(
        "broadcast_job_recipients",
        "user_id",
        existing_type=sa.BigInteger(),
        nullable=False,
    )
    op.drop_column("broadcast_job_recipients", "target_snapshot")
    op.drop_column("broadcast_job_recipients", "chat_id")
    op.drop_column("broadcast_job_recipients", "target_type")
    op.drop_column("broadcast_jobs", "target_fingerprint")
    op.drop_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        type_="check",
    )
    op.create_check_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        "audience IN ('all_users', 'active_members', 'pending', 'package')",
    )