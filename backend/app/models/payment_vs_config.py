from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PaymentVsConfig(Base):
    __tablename__ = "payment_vs_configs"

    legacy_admin_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=False,
    )

    caption: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default=text("''"),
    )

    image_file_id: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default=text("''"),
    )

    prices: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )

    legacy_updated_at: Mapped[datetime | None] = mapped_column(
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
