from sqlalchemy import BigInteger, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class VipPackage(Base):
    __tablename__ = "vip_packages"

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