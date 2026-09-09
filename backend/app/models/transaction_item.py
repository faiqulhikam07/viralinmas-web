from datetime import datetime

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TransactionItem(Base):
    __tablename__ = "transaction_items"

    __table_args__ = (
        UniqueConstraint(
            "transaction_code",
            "package_id",
            name="uq_transaction_items_transaction_package",
        ),
        Index(
            "ix_transaction_items_package",
            "package_id",
            "transaction_code",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    transaction_code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    package_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    package_name_snapshot: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    package_price_snapshot: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
    )