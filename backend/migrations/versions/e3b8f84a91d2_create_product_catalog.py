"""create product catalog

Revision ID: e3b8f84a91d2
Revises: bcf15b416529
Create Date: 2026-09-06
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e3b8f84a91d2"
down_revision: Union[str, Sequence[str], None] = "bcf15b416529"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


capability_availability = sa.Enum(
    "AVAILABLE",
    "PLANNED",
    "INTERNAL",
    name="capability_availability",
)

product_offer_type = sa.Enum(
    "RENTAL",
    "SOURCE",
    name="product_offer_type",
)


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_products_slug"), "products", ["slug"], unique=True)

    op.create_table(
        "capabilities",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("availability", capability_availability, nullable=False),
        sa.Column("is_customer_facing", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_index(op.f("ix_capabilities_key"), "capabilities", ["key"], unique=True)

    op.create_table(
        "product_plans",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("product_id", "code", name="uq_product_plans_product_code"),
        sa.UniqueConstraint("product_id", "slug", name="uq_product_plans_product_slug"),
    )
    op.create_index(op.f("ix_product_plans_product_id"), "product_plans", ["product_id"], unique=False)

    op.create_table(
        "product_offers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=140), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("offer_type", product_offer_type, nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["product_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_product_offers_plan_id"), "product_offers", ["plan_id"], unique=False)
    op.create_index(op.f("ix_product_offers_slug"), "product_offers", ["slug"], unique=True)

    op.create_table(
        "plan_capabilities",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("capability_id", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["capability_id"], ["capabilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["product_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id", "capability_id", name="uq_plan_capabilities_plan_capability"),
    )
    op.create_index(op.f("ix_plan_capabilities_capability_id"), "plan_capabilities", ["capability_id"], unique=False)
    op.create_index(op.f("ix_plan_capabilities_plan_id"), "plan_capabilities", ["plan_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_plan_capabilities_plan_id"), table_name="plan_capabilities")
    op.drop_index(op.f("ix_plan_capabilities_capability_id"), table_name="plan_capabilities")
    op.drop_table("plan_capabilities")

    op.drop_index(op.f("ix_product_offers_slug"), table_name="product_offers")
    op.drop_index(op.f("ix_product_offers_plan_id"), table_name="product_offers")
    op.drop_table("product_offers")

    op.drop_index(op.f("ix_product_plans_product_id"), table_name="product_plans")
    op.drop_table("product_plans")

    op.drop_index(op.f("ix_capabilities_key"), table_name="capabilities")
    op.drop_table("capabilities")

    op.drop_index(op.f("ix_products_slug"), table_name="products")
    op.drop_table("products")

    product_offer_type.drop(op.get_bind(), checkfirst=True)
    capability_availability.drop(op.get_bind(), checkfirst=True)
