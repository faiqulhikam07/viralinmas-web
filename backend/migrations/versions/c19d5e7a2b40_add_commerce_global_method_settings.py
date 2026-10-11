"""Global WEB Commerce manual method switches, disabled until OWNER enables.

Revision ID: c19d5e7a2b40
Revises: b82e7f9c41a0
"""
from alembic import op
import sqlalchemy as sa

revision = "c19d5e7a2b40"
down_revision = "b82e7f9c41a0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "commerce_manual_method_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("qris_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("dana_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_commerce_manual_method_settings_singleton"),
    )
    # Never activate payments automatically when installing a migration.
    op.execute("INSERT INTO commerce_manual_method_settings (id, qris_enabled, dana_enabled) VALUES (1, false, false)")


def downgrade() -> None:
    op.drop_table("commerce_manual_method_settings")
