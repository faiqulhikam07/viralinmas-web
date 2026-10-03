from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class BotRegistryData(BaseModel):
    id: int
    bot_key: str
    name: str
    bot_type: Literal["payment", "media"]
    telegram_bot_id: str | None
    username: str | None
    status: Literal["unknown", "online", "offline", "degraded"]
    is_active: bool
    last_seen_at: datetime | None
    created_at: datetime
    updated_at: datetime


class BotRegistryCreate(BaseModel):
    bot_key: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=100)
    bot_type: Literal["payment", "media"]
    telegram_bot_id: str | None = Field(default=None, max_length=50)
    username: str | None = Field(default=None, max_length=100)


class BotRegistryUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )
    telegram_bot_id: str | None = Field(
        default=None,
        max_length=50,
    )
    username: str | None = Field(
        default=None,
        max_length=100,
    )
    is_active: bool | None = None


class BotRegistryCreateRequest(BotRegistryCreate):
    """Covered mutation input: fresh OWNER password is mandatory."""

    owner_password: str


class BotRegistryUpdateRequest(BotRegistryUpdate):
    """Covered mutation input: fresh OWNER password is mandatory."""

    owner_password: str

class BotHeartbeat(BaseModel):
    status: Literal["online", "degraded"] = "online"

class BotMonitoringSummary(BaseModel):
    total: int
    online: int
    offline: int
    degraded: int
    unknown: int
    active: int
    inactive: int