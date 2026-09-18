from datetime import datetime

from pydantic import BaseModel


class CustomerData(BaseModel):
    id: int
    telegram_user_id: int
    telegram_username: str | None
    email: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
