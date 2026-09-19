"""bot definition and release metadata

Revision ID: 07b2b6590059
Revises: a41f8c2d7e90
Create Date: 2026-09-19 07:45:10.653153
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision: str = "07b2b6590059"
down_revision: Union[str, None] = "a41f8c2d7e90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bot_definitions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
        sa.UniqueConstraint("product_id", name="uq_bot_definitions_product"),
    )
    op.create_index(op.f("ix_bot_definitions_key"), "bot_definitions", ["key"], unique=False)
    op.create_index(op.f("ix_bot_definitions_product_id"), "bot_definitions", ["product_id"], unique=False)

    op.create_table(
        "bot_definition_releases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("definition_id", sa.Integer(), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("runtime_metadata", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["definition_id"], ["bot_definitions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("definition_id", "version", name="uq_bot_definition_releases_definition_version"),
    )
    op.create_index(op.f("ix_bot_definition_releases_definition_id"), "bot_definition_releases", ["definition_id"], unique=False)
    op.create_index(
        "ux_bot_definition_releases_one_current",
        "bot_definition_releases",
        ["definition_id"],
        unique=True,
        postgresql_where=sa.text("is_current = true"),
        sqlite_where=sa.text("is_current = 1"),
    )


def downgrade() -> None:
    op.drop_index(
        "ux_bot_definition_releases_one_current",
        table_name="bot_definition_releases",
    )
    op.drop_index(op.f("ix_bot_definition_releases_definition_id"), table_name="bot_definition_releases")
    op.drop_table("bot_definition_releases")

    op.drop_index(op.f("ix_bot_definitions_product_id"), table_name="bot_definitions")
    op.drop_index(op.f("ix_bot_definitions_key"), table_name="bot_definitions")
    op.drop_table("bot_definitions")
