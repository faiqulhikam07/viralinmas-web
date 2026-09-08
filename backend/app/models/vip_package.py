from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Integer,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class VipPackage(Base):
    __tablename__ = "vip_packages"

    __table_args__ = (
        CheckConstraint(
            (
                "duration_days IS NULL "
                "OR duration_days BETWEEN 1 AND 3650"
            ),
            name="ck_vip_packages_duration_days",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    nama: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    harga: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    duration_days: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    group_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    link: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    banner_file_id: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    caption: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    is_visible: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        server_default="1",
    )