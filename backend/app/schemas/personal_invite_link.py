from datetime import datetime

from pydantic import BaseModel


class PersonalInviteLinkData(BaseModel):
    id: int

    user_id: int
    package_id: int
    chat_id: int

    invite_link: str

    telegram_name: str | None

    creates_join_request: bool

    is_retired: bool

    retired_reason: str | None
    retired_at: datetime | None

    last_used_at: datetime | None

    created_by: int | None

    source: str

    created_at: datetime
    updated_at: datetime


class PersonalInviteLinkLookupData(BaseModel):
    found: bool

    user_id: int
    package_id: int

    link: PersonalInviteLinkData | None