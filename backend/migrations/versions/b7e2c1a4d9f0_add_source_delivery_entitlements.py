"""add source delivery entitlements

Revision ID: b7e2c1a4d9f0
Revises: c4a91f2e7b60
Create Date: 2026-09-24
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7e2c1a4d9f0"
down_revision: Union[str, Sequence[str], None] = "c4a91f2e7b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


commerce_purchase_status = sa.Enum("PAID", name="commerce_purchase_status")
source_entitlement_type = sa.Enum("SOURCE_CODE", name="source_entitlement_type")
source_entitlement_status = sa.Enum(
    "ACTIVE", "REVOKED", name="source_entitlement_status"
)
source_artifact_release_status = sa.Enum(
    "ACTIVE", "RETIRED", name="source_artifact_release_status"
)


def upgrade() -> None:
    # Portable composite-FK targets for the canonical order graph. Although
    # every leading ``id`` is already a primary key, PostgreSQL and SQLite
    # require an exact UNIQUE target for each composite foreign key.
    op.create_unique_constraint(
        "uq_commerce_orders_id_customer",
        "commerce_orders",
        ["id", "customer_id"],
    )
    op.create_unique_constraint(
        "uq_commerce_order_items_id_order",
        "commerce_order_items",
        ["id", "order_id"],
    )
    op.create_unique_constraint(
        "uq_commerce_order_items_id_product_plan_offer",
        "commerce_order_items",
        ["id", "product_id", "plan_id", "offer_id"],
    )
    op.create_unique_constraint(
        "uq_commerce_payments_id_order",
        "commerce_payments",
        ["id", "order_id"],
    )

    op.create_table(
        "commerce_purchases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("purchase_reference", sa.String(length=32), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("order_item_id", sa.Integer(), nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("offer_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            commerce_purchase_status,
            server_default="PAID",
            nullable=False,
        ),
        sa.Column("purchased_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["offer_id"], ["product_offers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["plan_id"], ["product_plans.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["order_id", "customer_id"],
            ["commerce_orders.id", "commerce_orders.customer_id"],
            name="fk_commerce_purchases_order_customer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id", "order_id"],
            ["commerce_order_items.id", "commerce_order_items.order_id"],
            name="fk_commerce_purchases_item_order",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id", "order_id"],
            ["commerce_payments.id", "commerce_payments.order_id"],
            name="fk_commerce_purchases_payment_order",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id", "product_id", "plan_id", "offer_id"],
            [
                "commerce_order_items.id",
                "commerce_order_items.product_id",
                "commerce_order_items.plan_id",
                "commerce_order_items.offer_id",
            ],
            name="fk_commerce_purchases_item_catalog",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id",
            "customer_id",
            name="uq_commerce_purchases_id_customer",
        ),
        sa.UniqueConstraint(
            "id",
            "order_id",
            "product_id",
            "plan_id",
            "offer_id",
            name="uq_commerce_purchases_id_commerce_identity",
        ),
    )
    op.create_index(
        op.f("ix_commerce_purchases_purchase_reference"),
        "commerce_purchases",
        ["purchase_reference"],
        unique=True,
    )
    op.create_index(
        op.f("ix_commerce_purchases_order_item_id"),
        "commerce_purchases",
        ["order_item_id"],
        unique=True,
    )
    for column in ("customer_id", "order_id", "payment_id"):
        op.create_index(
            op.f(f"ix_commerce_purchases_{column}"),
            "commerce_purchases",
            [column],
            unique=False,
        )

    op.create_table(
        "source_delivery_entitlements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entitlement_reference", sa.String(length=32), nullable=False),
        sa.Column("purchase_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("offer_id", sa.Integer(), nullable=False),
        sa.Column(
            "entitlement_type",
            source_entitlement_type,
            server_default="SOURCE_CODE",
            nullable=False,
        ),
        sa.Column(
            "status",
            source_entitlement_status,
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["purchase_id", "customer_id"],
            ["commerce_purchases.id", "commerce_purchases.customer_id"],
            name="fk_source_delivery_entitlements_purchase_customer",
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
            name="fk_source_delivery_entitlements_purchase_identity",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id",
            "product_id",
            "plan_id",
            name="uq_source_delivery_entitlements_id_product_plan",
        ),
    )
    op.create_index(
        op.f("ix_source_delivery_entitlements_entitlement_reference"),
        "source_delivery_entitlements",
        ["entitlement_reference"],
        unique=True,
    )
    op.create_index(
        op.f("ix_source_delivery_entitlements_purchase_id"),
        "source_delivery_entitlements",
        ["purchase_id"],
        unique=True,
    )
    for column in ("customer_id", "order_id", "status"):
        op.create_index(
            op.f(f"ix_source_delivery_entitlements_{column}"),
            "source_delivery_entitlements",
            [column],
            unique=False,
        )

    op.create_table(
        "source_artifact_releases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("release_reference", sa.String(length=32), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("artifact_reference", sa.String(length=160), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=True),
        sa.Column(
            "status",
            source_artifact_release_status,
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=False),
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
            "artifact_reference NOT LIKE '%/%'",
            name="ck_source_artifact_releases_reference_no_slash",
        ),
        sa.CheckConstraint(
            "artifact_reference NOT LIKE '%..%'",
            name="ck_source_artifact_releases_reference_no_dotdot",
        ),
        sa.ForeignKeyConstraint(["plan_id"], ["product_plans.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "product_id",
            "plan_id",
            "version",
            name="uq_source_artifact_releases_product_plan_version",
        ),
        sa.UniqueConstraint(
            "id",
            "product_id",
            "plan_id",
            name="uq_source_artifact_releases_id_product_plan",
        ),
    )
    op.create_index(
        op.f("ix_source_artifact_releases_release_reference"),
        "source_artifact_releases",
        ["release_reference"],
        unique=True,
    )
    op.create_index(
        op.f("ix_source_artifact_releases_artifact_reference"),
        "source_artifact_releases",
        ["artifact_reference"],
        unique=True,
    )
    for column in ("product_id", "plan_id", "status"):
        op.create_index(
            op.f(f"ix_source_artifact_releases_{column}"),
            "source_artifact_releases",
            [column],
            unique=False,
        )

    op.create_table(
        "source_delivery_entitlement_releases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entitlement_id", sa.Integer(), nullable=False),
        sa.Column("release_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["entitlement_id", "product_id", "plan_id"],
            [
                "source_delivery_entitlements.id",
                "source_delivery_entitlements.product_id",
                "source_delivery_entitlements.plan_id",
            ],
            name="fk_source_delivery_grants_entitlement_product_plan",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["release_id", "product_id", "plan_id"],
            [
                "source_artifact_releases.id",
                "source_artifact_releases.product_id",
                "source_artifact_releases.plan_id",
            ],
            name="fk_source_delivery_grants_release_product_plan",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "entitlement_id",
            "release_id",
            name="uq_source_delivery_entitlement_release",
        ),
    )
    op.create_index(
        op.f("ix_source_delivery_entitlement_releases_entitlement_id"),
        "source_delivery_entitlement_releases",
        ["entitlement_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_source_delivery_entitlement_releases_release_id"),
        "source_delivery_entitlement_releases",
        ["release_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_source_delivery_entitlement_releases_release_id"),
        table_name="source_delivery_entitlement_releases",
    )
    op.drop_index(
        op.f("ix_source_delivery_entitlement_releases_entitlement_id"),
        table_name="source_delivery_entitlement_releases",
    )
    op.drop_table("source_delivery_entitlement_releases")

    for column in ("status", "plan_id", "product_id"):
        op.drop_index(
            op.f(f"ix_source_artifact_releases_{column}"),
            table_name="source_artifact_releases",
        )
    op.drop_index(
        op.f("ix_source_artifact_releases_artifact_reference"),
        table_name="source_artifact_releases",
    )
    op.drop_index(
        op.f("ix_source_artifact_releases_release_reference"),
        table_name="source_artifact_releases",
    )
    op.drop_table("source_artifact_releases")

    for column in ("status", "order_id", "customer_id"):
        op.drop_index(
            op.f(f"ix_source_delivery_entitlements_{column}"),
            table_name="source_delivery_entitlements",
        )
    op.drop_index(
        op.f("ix_source_delivery_entitlements_purchase_id"),
        table_name="source_delivery_entitlements",
    )
    op.drop_index(
        op.f("ix_source_delivery_entitlements_entitlement_reference"),
        table_name="source_delivery_entitlements",
    )
    op.drop_table("source_delivery_entitlements")

    for column in ("payment_id", "order_id", "customer_id"):
        op.drop_index(
            op.f(f"ix_commerce_purchases_{column}"),
            table_name="commerce_purchases",
        )
    op.drop_index(
        op.f("ix_commerce_purchases_order_item_id"),
        table_name="commerce_purchases",
    )
    op.drop_index(
        op.f("ix_commerce_purchases_purchase_reference"),
        table_name="commerce_purchases",
    )
    op.drop_table("commerce_purchases")

    op.drop_constraint(
        "uq_commerce_payments_id_order",
        "commerce_payments",
        type_="unique",
    )
    op.drop_constraint(
        "uq_commerce_order_items_id_product_plan_offer",
        "commerce_order_items",
        type_="unique",
    )
    op.drop_constraint(
        "uq_commerce_order_items_id_order",
        "commerce_order_items",
        type_="unique",
    )
    op.drop_constraint(
        "uq_commerce_orders_id_customer",
        "commerce_orders",
        type_="unique",
    )

    source_artifact_release_status.drop(op.get_bind(), checkfirst=True)
    source_entitlement_status.drop(op.get_bind(), checkfirst=True)
    source_entitlement_type.drop(op.get_bind(), checkfirst=True)
    commerce_purchase_status.drop(op.get_bind(), checkfirst=True)
