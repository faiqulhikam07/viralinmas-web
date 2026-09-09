from datetime import datetime
from typing import Literal

from pydantic import BaseModel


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
