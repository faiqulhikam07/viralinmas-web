from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ManualClaim(Base):
    __tablename__ = "manual_claims"

    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('pending', 'processing', 'completed', 'cancelled')",
            name="ck_manual_claims_status",
        ),
        Index(
            "ix_manual_claims_status_created",
            "status",
            text("created_at DESC"),
        ),
    )

    claim_code: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )

    package_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    package_name_snapshot: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    owner_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    customer_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="pending",
    )

    claimed_user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    transaction_code: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
    )