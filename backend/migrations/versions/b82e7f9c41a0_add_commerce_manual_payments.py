"""Commerce manual payment proof and review.

Revision ID: b82e7f9c41a0
Revises: 7a8b9c0d1e2f
"""
from alembic import op
import sqlalchemy as sa

revision = "b82e7f9c41a0"
down_revision = "7a8b9c0d1e2f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "commerce_manual_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("commerce_payments.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("method", sa.String(16), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("qris_image_url", sa.String(2048)),
        sa.Column("review_status", sa.String(24), nullable=False),
        sa.Column("proof_content", sa.LargeBinary()),
        sa.Column("proof_mime", sa.String(32)),
        sa.Column("proof_sha256", sa.String(64)),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decided_by_id", sa.Integer(), sa.ForeignKey("admin_users.id")),
        sa.Column("decision_reason", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("commerce_manual_payments")
