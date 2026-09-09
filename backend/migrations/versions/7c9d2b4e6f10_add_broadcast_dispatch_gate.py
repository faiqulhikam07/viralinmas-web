"""add broadcast dispatch gate

Revision ID: 7c9d2b4e6f10
Revises: 44e43b77a691
"""

from alembic import op
import sqlalchemy as sa


revision = "7c9d2b4e6f10"
down_revision = "44e43b77a691"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "broadcast_jobs",
        sa.Column("execution_requested_by", sa.Integer(), nullable=True),
    )
    op.add_column(
        "broadcast_jobs",
        sa.Column(
            "execution_requested_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_broadcast_jobs_execution_queue",
        "broadcast_jobs",
        ["status", "execution_requested_at", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_broadcast_jobs_execution_queue",
        table_name="broadcast_jobs",
    )
    op.drop_column("broadcast_jobs", "execution_requested_at")
    op.drop_column("broadcast_jobs", "execution_requested_by")
