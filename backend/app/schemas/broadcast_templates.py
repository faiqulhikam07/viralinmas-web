from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)


BroadcastMediaTypeValue = Literal[
    "text",
    "photo",
    "video",
]


class BroadcastTemplateData(BaseModel):
    id: int
    name: str

    media_type: BroadcastMediaTypeValue

    file_id: str | None
    caption: str

    button_text: str | None
    button_url: str | None

    legacy_created_by: int | None

    created_at: datetime
    updated_at: datetime


class BroadcastTemplateMutationBase(
    BaseModel
):
    name: str = Field(
        min_length=1,
        max_length=255,
    )

    media_type: BroadcastMediaTypeValue

    file_id: str | None = Field(
        default=None,
        max_length=2000,
    )

    caption: str = Field(
        min_length=1,
        max_length=10000,
    )

    button_text: str | None = Field(
        default=None,
        max_length=255,
    )

    button_url: str | None = Field(
        default=None,
        max_length=2000,
    )

    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    confirmation: str

    @field_validator(
        "name",
        "caption",
        "reason",
    )
    @classmethod
    def normalize_required_text(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if not clean:
            raise ValueError(
                "Field wajib diisi."
            )

        return clean

    @field_validator(
        "file_id",
        "button_text",
        "button_url",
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

    @field_validator("confirmation")
    @classmethod
    def validate_confirmation(
        cls,
        value: str,
    ) -> str:
        if (
            value.strip().upper()
            != "BROADCAST"
        ):
            raise ValueError(
                "Confirmation harus "
                "BROADCAST."
            )

        return "BROADCAST"

    @model_validator(mode="after")
    def validate_media_and_button(
        self,
    ):
        if self.media_type == "text":
            self.file_id = None

        elif not self.file_id:
            raise ValueError(
                "PHOTO/VIDEO membutuhkan "
                "Telegram file_id."
            )

        if bool(
            self.button_text
        ) != bool(
            self.button_url
        ):
            raise ValueError(
                "Button text dan button URL "
                "harus diisi berpasangan."
            )

        return self


class BroadcastTemplateCreate(
    BroadcastTemplateMutationBase
):
    pass


class BroadcastTemplateUpdate(
    BroadcastTemplateMutationBase
):
    pass


class BroadcastTemplateUpdateRequest(
    BroadcastTemplateUpdate
):
    owner_password: str
