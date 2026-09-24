"""add rental entitlement and order duration snapshot

Revision ID: c8f3d2a5e1b7
Revises: b7e2c1a4d9f0
Create Date: 2026-09-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8f3d2a5e1b7"
down_revision: Union[str, Sequence[str], None] = "b7e2c1a4d9f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


rental_entitlement_status = sa.Enum(
    "ACTIVE", "EXPIRED", name="rental_entitlement_status"
)


def upgrade() -> None:
    op.add_column(
        "commerce_order_items",
        sa.Column("duration_days", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        "ck_commerce_order_items_duration_days",
        "commerce_order_items",
        "duration_days IS NULL OR duration_days BETWEEN 1 AND 3650",
    )
    op.create_check_constraint(
        "ck_commerce_order_items_source_duration_null",
        "commerce_order_items",
        "LOWER(offer_type) <> 'source' OR duration_days IS NULL",
    )

    op.create_table(
        "rental_entitlements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entitlement_reference", sa.String(length=32), nullable=False),
        sa.Column("purchase_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("offer_id", sa.Integer(), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            rental_entitlement_status,
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "duration_days BETWEEN 1 AND 3650",
            name="ck_rental_entitlements_duration_days",
        ),
        sa.CheckConstraint(
            "expires_at > starts_at",
            name="ck_rental_entitlements_expiry_after_start",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_id", "customer_id"],
            ["commerce_purchases.id", "commerce_purchases.customer_id"],
            name="fk_rental_entitlements_purchase_customer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_id", "order_id", "product_id", "plan_id", "offer_id"],
            [
                "commerce_purchases.id",
                "commerce_purchases.order_id",
                "commerce_purchases.product_id",
                "commerce_purchases.plan_id",
                "commerce_purchases.offer_id",
            ],
            name="fk_rental_entitlements_purchase_identity",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "purchase_id",
            name="uq_rental_entitlements_purchase",
        ),
    )
    op.create_index(
        op.f("ix_rental_entitlements_entitlement_reference"),
        "rental_entitlements",
        ["entitlement_reference"],
        unique=True,
    )
    for column in ("purchase_id", "customer_id", "order_id", "status"):
        op.create_index(
            op.f(f"ix_rental_entitlements_{column}"),
            "rental_entitlements",
            [column],
            unique=False,
        )


def downgrade() -> None:
    for column in ("status", "order_id", "customer_id", "purchase_id"):
        op.drop_index(
            op.f(f"ix_rental_entitlements_{column}"),
            table_name="rental_entitlements",
        )
    op.drop_index(
        op.f("ix_rental_entitlements_entitlement_reference"),
        table_name="rental_entitlements",
    )
    op.drop_table("rental_entitlements")
    rental_entitlement_status.drop(op.get_bind(), checkfirst=True)

    op.drop_constraint(
        "ck_commerce_order_items_source_duration_null",
        "commerce_order_items",
        type_="check",
    )
    op.drop_constraint(
        "ck_commerce_order_items_duration_days",
        "commerce_order_items",
        type_="check",
    )
    op.drop_column("commerce_order_items", "duration_days")
