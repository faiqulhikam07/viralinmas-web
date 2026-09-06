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


class MemberLink(Base):
    __tablename__ = "member_links"

    __table_args__ = (
        Index(
            "ix_member_links_user_status",
            "user_id",
            "status",
        ),
        Index(
            "ux_member_links_transaction_package_active",
            "transaction_code",
            "package_id",
            unique=True,
            postgresql_where=text(
                "transaction_code IS NOT NULL "
                "AND btrim(transaction_code) <> '' "
                "AND package_id IS NOT NULL "
                "AND status = 'Aktif'"
            ),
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

    username: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    link: Mapped[str | None] = mapped_column(
        Text,
        unique=True,
        nullable=True,
    )

    chat_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    group_name: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        server_default="Aktif",
    )

    promo: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    join_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
    )

    transaction_code: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    package_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )