from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)


PaymentChannelPurposeValue = Literal[
    "testimonial",
    "connected",
]

PaymentChannelAccessValue = Literal[
    "public",
    "private",
]

PaymentChannelStatusValue = Literal[
    "unknown",
    "active",
    "inactive",
]


class PaymentChannelData(BaseModel):
    id: int
    name: str

    purpose: PaymentChannelPurposeValue
    access_type: PaymentChannelAccessValue

    chat_id: int | None
    username: str | None
    link: str | None

    status: PaymentChannelStatusValue

    last_checked_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PaymentChannelMutationBase(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=255,
    )

    purpose: PaymentChannelPurposeValue

    access_type: PaymentChannelAccessValue

    chat_id: int | None = None

    username: str | None = Field(
        default=None,
        max_length=255,
    )

    link: str | None = Field(
        default=None,
        max_length=2000,
    )

    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    confirmation: str

    @field_validator("name")
    @classmethod
    def normalize_name(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if not clean:
            raise ValueError(
                "Nama channel wajib diisi."
            )

        return clean

    @field_validator("username")
    @classmethod
    def normalize_username(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        clean = value.strip()

        if clean.startswith("@"):
            clean = clean[1:]

        return clean or None

    @field_validator("link")
    @classmethod
    def normalize_link(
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
            != "CHANNEL"
        ):
            raise ValueError(
                "Confirmation harus CHANNEL."
            )

        return "CHANNEL"

    @model_validator(mode="after")
    def validate_identifier(self):
        if (
            self.chat_id is None
            and not self.username
            and not self.link
        ):
            raise ValueError(
                "Minimal satu identifier Telegram "
                "wajib tersedia."
            )

        return self


class PaymentChannelCreate(
    PaymentChannelMutationBase
):
    pass


class PaymentChannelUpdate(
    PaymentChannelMutationBase
):
    pass


class PaymentChannelUpdateRequest(
    PaymentChannelUpdate
):
    owner_password: str


class PaymentChannelReasonBase(BaseModel):
    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    @field_validator("reason")
    @classmethod
    def normalize_lifecycle_reason(cls, value: str) -> str:
        clean = value.strip()
        if len(clean) < 3:
            raise ValueError("Reason minimal 3 karakter.")
        return clean


class PaymentChannelLifecycleUpdate(PaymentChannelReasonBase):
    retired: bool

    confirmation: Literal["CHANNEL"]


class PaymentChannelLifecycleUpdateRequest(
    PaymentChannelLifecycleUpdate
):
    owner_password: str


class PaymentChannelLifecycleData(BaseModel):
    id: int
    retired: bool
    status: PaymentChannelStatusValue
    changed: bool


class PaymentChannelDeleteRequest(PaymentChannelReasonBase):
    confirmation: Literal["HAPUS"]


class PaymentChannelDeleteRequestPayload(
    PaymentChannelDeleteRequest
):
    owner_password: str


class PaymentChannelDeleteData(BaseModel):
    deleted: bool
    id: int
