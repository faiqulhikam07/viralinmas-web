from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)


class PaymentVsConfigData(BaseModel):
    legacy_admin_id: int

    caption: str
    image_file_id: str
    prices: list[Any]

    legacy_updated_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PaymentVsConfigUpdate(
    BaseModel
):
    caption: str = Field(
        max_length=10000,
    )

    image_file_id: str = Field(
        max_length=2000,
    )

    prices: list[Any] = Field(
        max_length=200,
    )

    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    confirmation: str

    @field_validator(
        "caption",
        "image_file_id",
    )
    @classmethod
    def normalize_text(
        cls,
        value: str,
    ) -> str:
        return value.strip()

    @field_validator("reason")
    @classmethod
    def normalize_reason(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if len(clean) < 3:
            raise ValueError(
                "Reason minimal 3 karakter."
            )

        return clean

    @field_validator("confirmation")
    @classmethod
    def validate_confirmation(
        cls,
        value: str,
    ) -> str:
        if (
            value.strip().upper()
            != "VCS"
        ):
            raise ValueError(
                "Confirmation harus VCS."
            )

        return "VCS"


class PaymentVsConfigUpdateRequest(
    PaymentVsConfigUpdate
):
    owner_password: str
