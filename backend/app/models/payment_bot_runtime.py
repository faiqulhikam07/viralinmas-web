from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PaymentBotAdmin(Base):
    __tablename__ = "payment_bot_admins"

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=False,
    )

    nama: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    vs_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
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


class PaymentRuntimeState(Base):
    __tablename__ = "payment_runtime_state"

    __table_args__ = (
        Index(
            "ix_payment_runtime_state_namespace_status",
            "namespace",
            "status",
        ),
    )

    namespace: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )

    item_key: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )

    data: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    status: Mapped[str | None] = mapped_column(
        Text,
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
