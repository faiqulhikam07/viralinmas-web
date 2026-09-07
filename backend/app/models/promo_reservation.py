from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Index,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PromoReservation(Base):
    __tablename__ = "promo_reservations"

    __table_args__ = (
        Index(
            "ix_promo_reservations_promo_status",
            "promo_code",
            "status",
        ),
        Index(
            "ix_promo_reservations_user_id",
            "user_id",
        ),
    )

    transaction_code: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )

    promo_code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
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
