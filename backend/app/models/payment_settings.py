from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PaymentSettings(Base):
    __tablename__ = "payment_settings"

    __table_args__ = (
        CheckConstraint(
            "id = 1",
            name="ck_payment_settings_singleton",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        default=1,
        server_default=text("1"),
    )

    maintenance_mode: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    dana_number: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    qris_file_id: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    banner_file_id: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    main_caption: Mapped[str | None] = mapped_column(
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
        onupdate=func.now(),
    )
