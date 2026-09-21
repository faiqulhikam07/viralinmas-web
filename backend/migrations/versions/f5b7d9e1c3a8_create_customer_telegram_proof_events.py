"""create customer telegram proof events

Revision ID: f5b7d9e1c3a8
Revises: d4a8e3f1b2c5
"""

from typing import Union

from alembic import op
import sqlalchemy as sa


revision: str = "f5b7d9e1c3a8"
down_revision: Union[str, None] = "d4a8e3f1b2c5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customer_telegram_proof_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id_hash", sa.String(length=64), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("key_id", sa.String(length=100), nullable=False),
        sa.Column("bot_key", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customer_telegram_proof_events_event_id_hash", "customer_telegram_proof_events", ["event_id_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_customer_telegram_proof_events_event_id_hash", table_name="customer_telegram_proof_events")
    op.drop_table("customer_telegram_proof_events")
