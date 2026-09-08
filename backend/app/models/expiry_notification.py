from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ExpiryNotification(Base):
    __tablename__ = "expiry_notifications"

    __table_args__ = (
        UniqueConstraint(
            "entitlement_id",
            "reminder_days",
            "expires_at",
            name="uq_expiry_notifications_cycle",
        ),
        CheckConstraint(
            "reminder_days IN (1, 3)",
            name="ck_expiry_notifications_reminder_days",
        ),
        CheckConstraint(
            (
                "status IN "
                "('planned', 'processing', 'sent', 'failed')"
            ),
            name="ck_expiry_notifications_status",
        ),
        CheckConstraint(
            "attempt_count >= 0",
            name="ck_expiry_notifications_attempt_count",
        ),
        Index(
            "ix_expiry_notifications_claim",
            "status",
            "next_attempt_at",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    entitlement_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    reminder_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="planned",
    )

    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )

    next_attempt_at: Mapped[datetime | None] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=True,
        )
    )

    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
