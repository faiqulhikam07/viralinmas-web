"""create customer telegram login requests

Revision ID: d4a8e3f1b2c5
Revises: 7c1d9e4a2b6f
Create Date: 2026-09-21
"""

from typing import Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4a8e3f1b2c5"
down_revision: Union[str, None] = "7c1d9e4a2b6f"
branch_labels = None
depends_on = None

login_status = sa.Enum(
    "PENDING",
    "VERIFIED",
    "CONSUMED",
    name="customer_telegram_login_request_status",
)


def upgrade() -> None:
    op.create_table(
        "customer_telegram_login_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("challenge_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            login_status,
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_telegram_user_id", sa.BigInteger(), nullable=True),
        sa.Column("verified_telegram_username", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "status IN ('PENDING', 'VERIFIED', 'CONSUMED')",
            name="ck_customer_telegram_login_requests_status",
        ),
    )
    op.create_index(
        "ix_customer_telegram_login_requests_challenge_hash",
        "customer_telegram_login_requests",
        ["challenge_hash"],
        unique=True,
    )
    op.create_index(
        "ix_customer_telegram_login_requests_status",
        "customer_telegram_login_requests",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_customer_telegram_login_requests_expires_at",
        "customer_telegram_login_requests",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_customer_telegram_login_requests_verified_telegram_user_id",
        "customer_telegram_login_requests",
        ["verified_telegram_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_customer_telegram_login_requests_verified_telegram_user_id",
        table_name="customer_telegram_login_requests",
    )
    op.drop_index(
        "ix_customer_telegram_login_requests_expires_at",
        table_name="customer_telegram_login_requests",
    )
    op.drop_index(
        "ix_customer_telegram_login_requests_status",
        table_name="customer_telegram_login_requests",
    )
    op.drop_index(
        "ix_customer_telegram_login_requests_challenge_hash",
        table_name="customer_telegram_login_requests",
    )
    op.drop_table("customer_telegram_login_requests")
    login_status.drop(op.get_bind(), checkfirst=True)
