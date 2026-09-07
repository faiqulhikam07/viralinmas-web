import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PaymentChannelPurpose(str, enum.Enum):
    TESTIMONIAL = "testimonial"
    CONNECTED = "connected"


class TelegramChannelAccessType(str, enum.Enum):
    PUBLIC = "public"
    PRIVATE = "private"


class PaymentChannelStatus(str, enum.Enum):
    UNKNOWN = "unknown"
    ACTIVE = "active"
    INACTIVE = "inactive"


class PaymentChannel(Base):
    __tablename__ = "payment_channels"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    purpose: Mapped[PaymentChannelPurpose] = mapped_column(
        Enum(
            PaymentChannelPurpose,
            name="payment_channel_purpose",
        ),
        nullable=False,
        index=True,
    )

    access_type: Mapped[TelegramChannelAccessType] = mapped_column(
        Enum(
            TelegramChannelAccessType,
            name="telegram_channel_access_type",
        ),
        nullable=False,
    )

    chat_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        index=True,
    )

    username: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    link: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[PaymentChannelStatus] = mapped_column(
        Enum(
            PaymentChannelStatus,
            name="payment_channel_status",
        ),
        nullable=False,
        default=PaymentChannelStatus.UNKNOWN,
        index=True,
    )

    last_checked_at: Mapped[datetime | None] = mapped_column(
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
        onupdate=func.now(),
    )
