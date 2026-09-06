from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Index,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PaymentTransaction(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        Index(
            "ux_transactions_transaction_code",
            "transaction_code",
            unique=True,
            postgresql_where=text(
                "transaction_code IS NOT NULL "
                "AND btrim(transaction_code) <> ''"
            ),
        ),
        Index(
            "ux_transactions_one_active_per_user",
            "user_id",
            unique=True,
            postgresql_where=text(
                "user_id IS NOT NULL "
                "AND status IN ('pending', 'processing')"
            ),
        ),
        Index(
            "ix_transactions_user_created",
            "user_id",
            text("created_at DESC"),
        ),
        Index(
            "ix_transactions_status_created",
            "status",
            text("created_at DESC"),
        ),
        Index(
            "ix_transactions_source_created",
            "source",
            text("created_at DESC"),
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    package_type: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    package_label: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    harga_bayar: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    promo_used: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        server_default="pending",
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
    )

    transaction_code: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    source: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        server_default="self_service",
    )

    created_by: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    proof_file_id: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )