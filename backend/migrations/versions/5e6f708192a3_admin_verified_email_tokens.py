"""admin verified email and auth tokens

Revision ID: 5e6f708192a3
Revises: 4d5e6f708192
Create Date: 2026-10-03 04:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5e6f708192a3"
down_revision: Union[str, None] = "4d5e6f708192"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "admin_users",
        sa.Column("email", sa.String(length=320), nullable=True),
    )
    op.add_column(
        "admin_users",
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_admin_users_email"),
        "admin_users",
        ["email"],
        unique=True,
    )

    op.create_table(
        "admin_auth_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_user_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=40), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["admin_user_id"],
            ["admin_users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        op.f("ix_admin_auth_tokens_admin_user_id"),
        "admin_auth_tokens",
        ["admin_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_admin_auth_tokens_expires_at"),
        "admin_auth_tokens",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_admin_auth_tokens_token_hash"),
        "admin_auth_tokens",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_admin_auth_tokens_admin_purpose",
        "admin_auth_tokens",
        ["admin_user_id", "purpose"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_admin_auth_tokens_admin_purpose",
        table_name="admin_auth_tokens",
    )
    op.drop_index(
        op.f("ix_admin_auth_tokens_token_hash"),
        table_name="admin_auth_tokens",
    )
    op.drop_index(
        op.f("ix_admin_auth_tokens_expires_at"),
        table_name="admin_auth_tokens",
    )
    op.drop_index(
        op.f("ix_admin_auth_tokens_admin_user_id"),
        table_name="admin_auth_tokens",
    )
    op.drop_table("admin_auth_tokens")

    op.drop_index(op.f("ix_admin_users_email"), table_name="admin_users")
    op.drop_column("admin_users", "email_verified_at")
    op.drop_column("admin_users", "email")
