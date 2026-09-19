"""bot instance metadata

Revision ID: 1e2f3a4b5c6d
Revises: 07b2b6590059
Create Date: 2026-09-19 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "1e2f3a4b5c6d"
down_revision: Union[str, None] = "07b2b6590059"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bot_instances",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("instance_key", sa.String(length=100), nullable=False),
        sa.Column("definition_id", sa.Integer(), nullable=False),
        sa.Column("release_id", sa.Integer(), nullable=True),
        sa.Column(
            "ownership",
            sa.Enum("customer", "internal", name="bot_instance_ownership"),
            nullable=False,
        ),
        sa.Column("customer_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["definition_id"], ["bot_definitions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["release_id"], ["bot_definition_releases.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instance_key"),
    )
    op.create_index(
        op.f("ix_bot_instances_definition_id"), "bot_instances", ["definition_id"], unique=False
    )
    op.create_index(
        op.f("ix_bot_instances_release_id"), "bot_instances", ["release_id"], unique=False
    )
    op.create_index(
        op.f("ix_bot_instances_customer_id"), "bot_instances", ["customer_id"], unique=False
    )
    op.create_index(
        op.f("ix_bot_instances_instance_key"), "bot_instances", ["instance_key"], unique=False
    )
    op.create_check_constraint(
        "ck_bot_instances_ownership_customer",
        "bot_instances",
        "(ownership = 'customer' AND customer_id IS NOT NULL) OR (ownership = 'internal' AND customer_id IS NULL)",
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_bot_instances_instance_key"), table_name="bot_instances")
    op.drop_index(op.f("ix_bot_instances_customer_id"), table_name="bot_instances")
    op.drop_index(op.f("ix_bot_instances_release_id"), table_name="bot_instances")
    op.drop_index(op.f("ix_bot_instances_definition_id"), table_name="bot_instances")
    op.drop_table("bot_instances")
    bot_instance_ownership = sa.Enum("customer", "internal", name="bot_instance_ownership")
    bot_instance_ownership.drop(op.get_bind(), checkfirst=True)