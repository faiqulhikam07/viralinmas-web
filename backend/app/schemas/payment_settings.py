from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)


class PaymentSettingsData(BaseModel):
    id: int

    maintenance_mode: bool

    dana_number: str | None
    qris_file_id: str | None
    banner_file_id: str | None
    main_caption: str | None

    created_at: datetime
    updated_at: datetime


class PaymentSettingsUpdateRequest(BaseModel):
    maintenance_mode: bool

    dana_number: str | None = Field(
        default=None,
        max_length=100,
    )

    qris_file_id: str | None = Field(
        default=None,
        max_length=2000,
    )

    banner_file_id: str | None = Field(
        default=None,
        max_length=2000,
    )

    main_caption: str | None = Field(
        default=None,
        max_length=4096,
    )

    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    confirmation: str

    @field_validator(
        "dana_number",
        "qris_file_id",
        "banner_file_id",
        "main_caption",
    )
    @classmethod
    def normalize_optional_text(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        clean = value.strip()

        return clean or None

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
            != "UPDATE"
        ):
            raise ValueError(
                "Confirmation harus UPDATE."
            )

        return "UPDATE"
