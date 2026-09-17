"""add monitor alert deliveries

Revision ID: f3a7c9e1b5d2
Revises: b7c4d1e9f2a3
Create Date: 2026-09-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f3a7c9e1b5d2"
down_revision: Union[str, None] = "b7c4d1e9f2a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Enum labels use MEMBER NAMES, matching SQLAlchemy's default Enum binding
# and the operations migration convention (cf. a3f6c9b2d5e8). op.create_table
# emits CREATE TYPE exactly once; do NOT pre-create with Enum.create().
MONITOR_DELIVERY_STATUS = sa.Enum(
    "SENT", "FAILED", "AMBIGUOUS",
    name="monitor_delivery_status",
)


def upgrade() -> None:
    op.create_table(
        "monitor_alert_deliveries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("alert_id", sa.Integer(), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("status", MONITOR_DELIVERY_STATUS, nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=100), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["alert_id"], ["operational_alerts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_monitor_alert_deliveries_alert_id", "monitor_alert_deliveries", ["alert_id"], unique=False)
    op.create_index("ix_monitor_alert_deliveries_chat_id", "monitor_alert_deliveries", ["chat_id"], unique=False)
    op.create_index("ix_monitor_alert_deliveries_status", "monitor_alert_deliveries", ["status"], unique=False)
    op.create_index("uq_monitor_alert_deliveries_alert_chat", "monitor_alert_deliveries", ["alert_id", "chat_id"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    record_count = bind.execute(
        sa.text("SELECT count(*) FROM monitor_alert_deliveries")
    ).scalar_one()
    if record_count:
        raise RuntimeError(
            "Refusing downgrade: monitor_alert_deliveries contains delivery history. "
            "Export and explicitly remove those records before retrying."
        )

    op.drop_index("uq_monitor_alert_deliveries_alert_chat", table_name="monitor_alert_deliveries")
    op.drop_index("ix_monitor_alert_deliveries_status", table_name="monitor_alert_deliveries")
    op.drop_index("ix_monitor_alert_deliveries_chat_id", table_name="monitor_alert_deliveries")
    op.drop_index("ix_monitor_alert_deliveries_alert_id", table_name="monitor_alert_deliveries")
    op.drop_table("monitor_alert_deliveries")

    MONITOR_DELIVERY_STATUS.drop(bind, checkfirst=True)
