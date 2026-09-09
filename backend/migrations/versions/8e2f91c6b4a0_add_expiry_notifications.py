"""add expiry notifications

Revision ID: 8e2f91c6b4a0
Revises: 7c9d2b4e6f10
"""

from alembic import op
import sqlalchemy as sa


revision = "8e2f91c6b4a0"
down_revision = "7c9d2b4e6f10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "vip_packages",
        sa.Column(
            "duration_days",
            sa.Integer(),
            nullable=True,
        ),
    )
    op.create_check_constraint(
        "ck_vip_packages_duration_days",
        "vip_packages",
        (
            "duration_days IS NULL "
            "OR duration_days BETWEEN 1 AND 3650"
        ),
    )

    op.add_column(
        "vip_entitlements",
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_vip_entitlements_expiry_queue",
        "vip_entitlements",
        ["status", "expires_at"],
        unique=False,
    )

    op.create_table(
        "expiry_notifications",
        sa.Column(
            "id",
            sa.BigInteger(),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column(
            "entitlement_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "reminder_days",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="planned",
            nullable=False,
        ),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "last_error",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "reminder_days IN (1, 3)",
            name="ck_expiry_notifications_reminder_days",
        ),
        sa.CheckConstraint(
            (
                "status IN "
                "('planned', 'processing', 'sent', 'failed')"
            ),
            name="ck_expiry_notifications_status",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0",
            name="ck_expiry_notifications_attempt_count",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "entitlement_id",
            "reminder_days",
            "expires_at",
            name="uq_expiry_notifications_cycle",
        ),
    )
    op.create_index(
        "ix_expiry_notifications_claim",
        "expiry_notifications",
        ["status", "next_attempt_at", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_expiry_notifications_claim",
        table_name="expiry_notifications",
    )
    op.drop_table("expiry_notifications")

    op.drop_index(
        "ix_vip_entitlements_expiry_queue",
        table_name="vip_entitlements",
    )
    op.drop_column(
        "vip_entitlements",
        "expires_at",
    )

    op.drop_constraint(
        "ck_vip_packages_duration_days",
        "vip_packages",
        type_="check",
    )
    op.drop_column(
        "vip_packages",
        "duration_days",
    )
