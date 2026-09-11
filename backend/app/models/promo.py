from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Integer,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Promo(Base):
    __tablename__ = "promos"

    __table_args__ = (
        CheckConstraint(
            "type IN ('fixed', 'percent')",
            name="ck_promos_type",
        ),
        CheckConstraint(
            "kuota IS NULL OR kuota >= 0",
            name="ck_promos_kuota_nonnegative",
        ),
        CheckConstraint(
            "terpakai IS NULL OR terpakai >= 0",
            name="ck_promos_terpakai_nonnegative",
        ),
        CheckConstraint(
            "harga IS NULL OR harga >= 0",
            name="ck_promos_harga_nonnegative",
        ),
        CheckConstraint(
            "persen IS NULL OR "
            "(persen >= 0 AND persen <= 100)",
            name="ck_promos_persen_range",
        ),
    )

    kode: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )

    kuota: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    terpakai: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        server_default=text("0"),
    )

    harga: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    persen: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    type: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
