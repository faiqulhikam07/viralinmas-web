"""add rental_entitlement_link to bot_instance

Revision ID: e8d7c6b5a4f3
Revises: c8f3d2a5e1b7
Create Date: 2026-09-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8d7c6b5a4f3"
down_revision: Union[str, Sequence[str], None] = "c8f3d2a5e1b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "bot_instances",
        sa.Column("rental_entitlement_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_bot_instances_rental_entitlement_id",
        "bot_instances",
        ["rental_entitlement_id"],
        unique=False,
    )
    op.create_unique_constraint(
        "uq_bot_instances_rental_entitlement",
        "bot_instances",
        ["rental_entitlement_id"],
    )
    op.create_foreign_key(
        "fk_bot_instances_rental_entitlement",
        "bot_instances",
        "rental_entitlements",
        ["rental_entitlement_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    # PostgreSQL requires the referenced (id, customer_id) pair to be UNIQUE
    # before the composite FK can be created, so this must precede it.
    op.create_unique_constraint(
        "uq_rental_entitlements_id_customer",
        "rental_entitlements",
        ["id", "customer_id"],
    )
    op.create_foreign_key(
        "fk_bot_instances_rental_entitlement_customer",
        "bot_instances",
        "rental_entitlements",
        ["rental_entitlement_id", "customer_id"],
        ["id", "customer_id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_bot_instances_rental_requires_customer",
        "bot_instances",
        "(rental_entitlement_id IS NULL) OR (ownership = 'customer' AND customer_id IS NOT NULL)",
    )


def downgrade() -> None:
    # Reverse of upgrade: drop dependents before the objects they reference.
    # The composite FK references uq_rental_entitlements_id_customer, so the
    # FK must be dropped before that unique constraint on PostgreSQL.
    op.drop_constraint(
        "ck_bot_instances_rental_requires_customer",
        "bot_instances",
        type_="check",
    )
    op.drop_constraint(
        "fk_bot_instances_rental_entitlement_customer",
        "bot_instances",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_rental_entitlements_id_customer",
        "rental_entitlements",
        type_="unique",
    )
    op.drop_constraint(
        "fk_bot_instances_rental_entitlement",
        "bot_instances",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_bot_instances_rental_entitlement",
        "bot_instances",
        type_="unique",
    )
    op.drop_index(
        "ix_bot_instances_rental_entitlement_id",
        table_name="bot_instances",
    )
    op.drop_column("bot_instances", "rental_entitlement_id")