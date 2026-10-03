from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)


class BotBlocklistData(BaseModel):
    id: int

    user_id: int
    username_snapshot: str | None

    reason: str

    is_blocked: bool

    blocked_by: int | None
    blocked_at: datetime

    unblocked_by: int | None
    unblocked_at: datetime | None

    source: str

    created_at: datetime
    updated_at: datetime


class BotBlockStatusData(BaseModel):
    user_id: int

    record_exists: bool
    is_blocked: bool

    record: BotBlocklistData | None


class BotBlockRequest(BaseModel):
    user_id: int = Field(
        gt=0,
    )

    username: str | None = Field(
        default=None,
        max_length=100,
    )

    reason: str = Field(
        min_length=1,
        max_length=2000,
    )

    confirmation: str

    owner_password: str

    @field_validator(
        "reason"
    )
    @classmethod
    def validate_reason(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if not clean:
            raise ValueError(
                "Reason wajib diisi."
            )

        return clean

    @field_validator(
        "username"
    )
    @classmethod
    def validate_username(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        clean = (
            value
            .strip()
            .lstrip("@")
        )

        return clean or None

    @field_validator(
        "confirmation"
    )
    @classmethod
    def validate_confirmation(
        cls,
        value: str,
    ) -> str:
        if value.strip().upper() != "BLOCK":
            raise ValueError(
                "Confirmation harus BLOCK."
            )

        return "BLOCK"


class BotUnblockRequest(BaseModel):
    reason: str = Field(
        min_length=1,
        max_length=2000,
    )

    confirmation: str

    owner_password: str

    @field_validator(
        "reason"
    )
    @classmethod
    def validate_reason(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if not clean:
            raise ValueError(
                "Reason wajib diisi."
            )

        return clean

    @field_validator(
        "confirmation"
    )
    @classmethod
    def validate_confirmation(
        cls,
        value: str,
    ) -> str:
        if value.strip().upper() != "UNBLOCK":
            raise ValueError(
                "Confirmation harus UNBLOCK."
            )

        return "UNBLOCK"