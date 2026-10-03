from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class TelegramActionData(BaseModel):
    id: int

    action_type: str
    bot_key: str

    user_id: int
    chat_id: int | None

    package_id: int | None
    package_name: str | None

    membership_action: str | None

    status: str
    attempt_count: int

    last_error: str | None
    idempotency_key: str

    payload: dict[str, Any]
    result: dict[str, Any] | None

    created_by: int | None

    created_at: datetime
    processed_at: datetime | None


class TelegramActionSummaryData(BaseModel):
    total: int

    planned: int
    processing: int

    completed: int
    failed: int

    cancelled: int


class TelegramActionListData(BaseModel):
    items: list[TelegramActionData]

    total: int
    page: int
    page_size: int
    total_pages: int


class TelegramActionCancelRequest(BaseModel):
    confirmation: Literal["CANCEL"]

    reason: str = Field(
        min_length=3,
        max_length=500,
    )
    owner_password: str


class TelegramActionRetryRequest(BaseModel):
    confirmation: Literal["RETRY"]

    reason: str = Field(
        min_length=3,
        max_length=500,
    )
    owner_password: str


class TelegramTransactionRecoveryRequest(
    BaseModel
):
    confirmation: Literal["RECOVER"]

    resolution: Literal[
        "DELIVERED",
        "NOT_DELIVERED",
    ]

    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    telegram_message_id: int | None = (
        Field(
            default=None,
            gt=0,
            strict=True,
        )
    )

    telegram_chat_id: int | None = Field(default=None, gt=0, strict=True)
    owner_password: str

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_delivered_identity(self) -> "TelegramTransactionRecoveryRequest":
        if self.resolution == "DELIVERED" and (
            self.telegram_message_id is None or self.telegram_chat_id is None
        ):
            raise ValueError("DELIVERED membutuhkan telegram_message_id dan telegram_chat_id.")
        return self
