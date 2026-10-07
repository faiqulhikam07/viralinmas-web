from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CommerceManualPayment(Base):
    """One private proof and review record per CommercePayment."""

    __tablename__ = "commerce_manual_payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(
        ForeignKey("commerce_payments.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    qris_image_url: Mapped[str | None] = mapped_column(String(2048))
    review_status: Mapped[str] = mapped_column(String(24), nullable=False, default="AWAITING_PROOF")
    proof_content: Mapped[bytes | None] = mapped_column(LargeBinary)
    proof_mime: Mapped[str | None] = mapped_column(String(32))
    proof_sha256: Mapped[str | None] = mapped_column(String(64))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id"))
    decision_reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
