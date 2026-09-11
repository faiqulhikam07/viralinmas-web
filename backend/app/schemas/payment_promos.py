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
    kuota: int | None = Field(
        default=None,
        ge=0,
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
