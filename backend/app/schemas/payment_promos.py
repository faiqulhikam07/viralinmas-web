import re
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)

PROMO_CODE_PATTERN = re.compile(r"^[A-Z0-9_-]+$")


class PaymentPromoValues(BaseModel):
    # Kuota is part of the write contract: the payment bot treats a
    # NULL quota as zero capacity, so a promo without quota would be
    # unusable through redemption. Legacy NULL rows stay readable via
    # PaymentPromoData, but no new write may produce one.
    kuota: int = Field(
        ge=1,
    )
    harga: int | None = Field(
        default=None,
        ge=0,
    )
    persen: int | None = Field(
        default=None,
        ge=0,
        le=100,
    )
    type: Literal["fixed", "percent"]

    @field_validator("kuota", mode="before")
    @classmethod
    def reject_null_kuota(cls, value: object) -> object:
        if value is None:
            raise ValueError(
                "Kuota promo wajib diisi minimal 1."
            )
        return value

    @model_validator(mode="after")
    def validate_discount_value(
        self,
    ) -> "PaymentPromoValues":
        if self.type == "fixed":
            if self.harga is None:
                raise ValueError(
                    "Promo fixed memerlukan harga."
                )
            if self.persen is not None:
                raise ValueError(
                    "Promo fixed tidak boleh memiliki persen."
                )
        else:
            if self.persen is None:
                raise ValueError(
                    "Promo percent memerlukan persen."
                )
            if self.harga is not None:
                raise ValueError(
                    "Promo percent tidak boleh memiliki harga."
                )
        return self


class PaymentPromoCreate(PaymentPromoValues):
    kode: str = Field(
        min_length=1,
        max_length=100,
    )

    @field_validator("kode")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError(
                "Kode promo tidak boleh kosong."
            )
        if not PROMO_CODE_PATTERN.fullmatch(normalized):
            raise ValueError(
                "Kode promo hanya boleh berisi huruf A-Z, angka, tanda - dan _."
            )
        return normalized


class PaymentPromoUpdate(PaymentPromoValues):
    pass


class PaymentPromoUpdateRequest(
    PaymentPromoUpdate
):
    owner_password: str


class PaymentPromoData(BaseModel):
    kode: str
    kuota: int | None
    terpakai: int
    harga: int | None
    persen: int | None
    type: Literal["fixed", "percent"]
    is_active: bool


class PaymentPromoLifecycleUpdate(BaseModel):
    is_active: bool


class PaymentPromoLifecycleUpdateRequest(
    PaymentPromoLifecycleUpdate
):
    owner_password: str
