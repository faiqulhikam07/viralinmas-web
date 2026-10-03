from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


SupportTicketStatusValue = Literal[
    "open",
    "replied",
    "closed",
]


class PaymentSupportTicketData(BaseModel):
    id: int
    user_id: int

    first_name: str
    username: str | None

    topic: str
    message: str

    status: SupportTicketStatusValue

    created_at: datetime
    replied_at: datetime | None
    updated_at: datetime

    legacy_owner_message_count: int


class PaymentSupportAction(BaseModel):
    request_id: str = Field(
        min_length=8,
        max_length=100,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    )

    @field_validator("request_id")
    @classmethod
    def normalize_request_id(cls, value: str) -> str:
        return value.strip()


class PaymentSupportActionRequest(
    PaymentSupportAction
):
    owner_password: str


class PaymentSupportReply(PaymentSupportAction):
    message: str = Field(min_length=1, max_length=3900)

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("message wajib diisi.")
        return clean


class PaymentSupportReplyRequest(
    PaymentSupportReply
):
    owner_password: str


class PaymentSupportTelegramActionData(BaseModel):
    id: int
    action_type: str
    status: str
    user_id: int
    chat_id: int | None
    idempotency_key: str
    payload: dict[str, Any]


class PaymentSupportActionData(BaseModel):
    ticket: PaymentSupportTicketData
    action: PaymentSupportTelegramActionData | None
    replayed: bool
