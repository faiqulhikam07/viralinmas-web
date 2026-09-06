from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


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


class TelegramActionRetryRequest(BaseModel):
    confirmation: Literal["RETRY"]

    reason: str = Field(
        min_length=3,
        max_length=500,
    )