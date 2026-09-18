"""create commerce payments

Revision ID: a41f8c2d7e90
Revises: 267bc76815de
Create Date: 2026-09-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a41f8c2d7e90"
down_revision: Union[str, Sequence[str], None] = "267bc76815de"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


commerce_payment_status = sa.Enum(
    "INITIATED",
    "PENDING",
    "PAID",
    "FAILED",
    "CANCELLED",
    "EXPIRED",
    name="commerce_payment_status",
)

_MONEY_UPPER_BOUND = 10**15


def upgrade() -> None:
    op.create_table(
        "commerce_payments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("payment_reference", sa.String(length=32), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.String(length=128), nullable=False),
        sa.Column("provider_code", sa.String(length=64), nullable=False),
        sa.Column("provider_payment_id", sa.String(length=128), nullable=True),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="IDR", nullable=False),
        sa.Column("status", commerce_payment_status, server_default="INITIATED", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_commerce_payments_amount_positive"),
        sa.CheckConstraint(f"amount <= {_MONEY_UPPER_BOUND}", name="ck_commerce_payments_amount_bound"),
        sa.ForeignKeyConstraint(["order_id"], ["commerce_orders.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    # Uniqueness enforced by the unique indexes below (repo convention per
    # 019c24190698: no redundant standalone unique constraint).
    op.create_index(op.f("ix_commerce_payments_payment_reference"), "commerce_payments", ["payment_reference"], unique=True)
    op.create_index(op.f("ix_commerce_payments_order_id"), "commerce_payments", ["order_id"], unique=False)
    op.create_index(op.f("ix_commerce_payments_request_id"), "commerce_payments", ["request_id"], unique=True)
    op.create_index(op.f("ix_commerce_payments_status"), "commerce_payments", ["status"], unique=False)
    # Backstop for max-one-ACTIVE-payment-per-order (INITIATED/PENDING).
    op.create_index(
        "ux_commerce_payments_one_active_per_order",
        "commerce_payments",
        ["order_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('INITIATED', 'PENDING')"),
    )


def downgrade() -> None:
    op.drop_index("ux_commerce_payments_one_active_per_order", table_name="commerce_payments")
    op.drop_index(op.f("ix_commerce_payments_status"), table_name="commerce_payments")
    op.drop_index(op.f("ix_commerce_payments_request_id"), table_name="commerce_payments")
    op.drop_index(op.f("ix_commerce_payments_order_id"), table_name="commerce_payments")
    op.drop_index(op.f("ix_commerce_payments_payment_reference"), table_name="commerce_payments")
    op.drop_table("commerce_payments")

    commerce_payment_status.drop(op.get_bind(), checkfirst=True)
