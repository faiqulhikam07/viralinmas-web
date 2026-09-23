"""add commerce payment webhook events

Revision ID: e6d2a70c9b13
Revises: f7a8b9c0d1e2
Create Date: 2026-09-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e6d2a70c9b13"
down_revision: Union[str, Sequence[str], None] = "f7a8b9c0d1e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


commerce_payment_webhook_outcome = sa.Enum(
    "APPLIED",
    "RECORDED",
    "NOOP",
    name="commerce_payment_webhook_outcome",
)

_MONEY_UPPER_BOUND = 10**15


def upgrade() -> None:
    """COM-009 durable provider-notification idempotency/audit storage.

    Purely additive: a new table, no column is added to, altered in, or
    dropped from any existing table.
    """
    op.create_table(
        "commerce_payment_webhook_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("provider_code", sa.String(length=64), nullable=False),
        sa.Column("provider_event_id", sa.String(length=128), nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=False),
        sa.Column("payment_reference", sa.String(length=32), nullable=False),
        sa.Column("invoice_number", sa.String(length=64), nullable=False),
        sa.Column("raw_status", sa.String(length=32), nullable=False),
        sa.Column("normalized_status", sa.String(length=32), nullable=False),
        sa.Column("outcome", commerce_payment_webhook_outcome, nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("payload_digest", sa.String(length=64), nullable=False),
        sa.Column("request_timestamp", sa.String(length=32), nullable=True),
        sa.Column("transaction_date", sa.String(length=64), nullable=True),
        sa.Column("service_id", sa.String(length=64), nullable=True),
        sa.Column("channel_id", sa.String(length=64), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "amount > 0",
            name="ck_commerce_payment_webhook_events_amount_positive",
        ),
        sa.CheckConstraint(
            f"amount <= {_MONEY_UPPER_BOUND}",
            name="ck_commerce_payment_webhook_events_amount_bound",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["commerce_payments.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Uniqueness enforced by the unique index below (repo convention per
    # 019c24190698: no redundant standalone unique constraint).
    op.create_index(
        "ux_commerce_payment_webhook_events_provider_event",
        "commerce_payment_webhook_events",
        ["provider_code", "provider_event_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_commerce_payment_webhook_events_payment_id"),
        "commerce_payment_webhook_events",
        ["payment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_commerce_payment_webhook_events_payment_reference"),
        "commerce_payment_webhook_events",
        ["payment_reference"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_commerce_payment_webhook_events_payment_reference"),
        table_name="commerce_payment_webhook_events",
    )
    op.drop_index(
        op.f("ix_commerce_payment_webhook_events_payment_id"),
        table_name="commerce_payment_webhook_events",
    )
    op.drop_index(
        "ux_commerce_payment_webhook_events_provider_event",
        table_name="commerce_payment_webhook_events",
    )
    op.drop_table("commerce_payment_webhook_events")

    commerce_payment_webhook_outcome.drop(op.get_bind(), checkfirst=True)
