import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CustomerTelegramLoginRequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    CONSUMED = "CONSUMED"


class CustomerTelegramLoginRequest(Base):
    __tablename__ = "customer_telegram_login_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    challenge_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    status: Mapped[CustomerTelegramLoginRequestStatus] = mapped_column(
        Enum(
            CustomerTelegramLoginRequestStatus,
            name="customer_telegram_login_request_status",
            values_callable=lambda members: [member.value for member in members],
        ),
        nullable=False,
        default=CustomerTelegramLoginRequestStatus.PENDING,
        server_default=CustomerTelegramLoginRequestStatus.PENDING.value,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    verified_telegram_user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        index=True,
    )
    verified_telegram_username: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'VERIFIED', 'CONSUMED')",
            name="ck_customer_telegram_login_requests_status",
        ),
    )
