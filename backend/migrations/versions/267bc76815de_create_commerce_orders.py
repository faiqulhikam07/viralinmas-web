"""create commerce orders

Revision ID: 267bc76815de
Revises: 1ba8446c8519
Create Date: 2026-09-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "267bc76815de"
down_revision: Union[str, Sequence[str], None] = "1ba8446c8519"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


commerce_order_status = sa.Enum(
    "DRAFT",
    "AWAITING_PAYMENT",
    "PAID",
    "CANCELLED",
    "EXPIRED",
    name="commerce_order_status",
)

_MONEY_UPPER_BOUND = 10**15


def upgrade() -> None:
    op.create_table(
        "commerce_orders",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_reference", sa.String(length=32), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("status", commerce_order_status, server_default="DRAFT", nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="IDR", nullable=False),
        sa.Column("subtotal_amount", sa.BigInteger(), nullable=False),
        sa.Column("total_amount", sa.BigInteger(), nullable=False),
        sa.Column("request_id", sa.String(length=128), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("subtotal_amount > 0", name="ck_commerce_orders_subtotal_positive"),
        sa.CheckConstraint("total_amount > 0", name="ck_commerce_orders_total_positive"),
        sa.CheckConstraint(f"subtotal_amount <= {_MONEY_UPPER_BOUND}", name="ck_commerce_orders_subtotal_bound"),
        sa.CheckConstraint(f"total_amount <= {_MONEY_UPPER_BOUND}", name="ck_commerce_orders_total_bound"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    # Uniqueness enforced by the unique indexes below (repo convention per
    # 019c24190698: no redundant standalone unique constraint).
    op.create_index(op.f("ix_commerce_orders_order_reference"), "commerce_orders", ["order_reference"], unique=True)
    op.create_index(op.f("ix_commerce_orders_customer_id"), "commerce_orders", ["customer_id"], unique=False)
    op.create_index(op.f("ix_commerce_orders_status"), "commerce_orders", ["status"], unique=False)
    op.create_index(op.f("ix_commerce_orders_request_id"), "commerce_orders", ["request_id"], unique=True)

    op.create_table(
        "commerce_order_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("offer_id", sa.Integer(), nullable=False),
        sa.Column("product_slug", sa.String(length=100), nullable=False),
        sa.Column("plan_slug", sa.String(length=100), nullable=False),
        sa.Column("offer_slug", sa.String(length=140), nullable=False),
        sa.Column("product_name", sa.String(length=120), nullable=False),
        sa.Column("plan_name", sa.String(length=120), nullable=False),
        sa.Column("offer_name", sa.String(length=160), nullable=False),
        sa.Column("offer_type", sa.String(length=20), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_amount", sa.BigInteger(), nullable=False),
        sa.Column("line_total", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_commerce_order_items_qty_positive"),
        sa.CheckConstraint("quantity <= 10000", name="ck_commerce_order_items_qty_bound"),
        sa.CheckConstraint("unit_amount > 0", name="ck_commerce_order_items_unit_positive"),
        sa.CheckConstraint("line_total > 0", name="ck_commerce_order_items_line_positive"),
        sa.CheckConstraint(f"unit_amount <= {_MONEY_UPPER_BOUND}", name="ck_commerce_order_items_unit_bound"),
        sa.CheckConstraint(f"line_total <= {_MONEY_UPPER_BOUND}", name="ck_commerce_order_items_line_bound"),
        sa.ForeignKeyConstraint(["offer_id"], ["product_offers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["commerce_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["product_plans.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_commerce_order_items_order_id"), "commerce_order_items", ["order_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_commerce_order_items_order_id"), table_name="commerce_order_items")
    op.drop_table("commerce_order_items")

    op.drop_index(op.f("ix_commerce_orders_request_id"), table_name="commerce_orders")
    op.drop_index(op.f("ix_commerce_orders_status"), table_name="commerce_orders")
    op.drop_index(op.f("ix_commerce_orders_customer_id"), table_name="commerce_orders")
    op.drop_index(op.f("ix_commerce_orders_order_reference"), table_name="commerce_orders")
    op.drop_table("commerce_orders")

    commerce_order_status.drop(op.get_bind(), checkfirst=True)
