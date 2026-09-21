from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.customer import CustomerData


class TelegramLoginRequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TelegramLoginRequestData(BaseModel):
    challenge: str
    start_parameter: str
    expires_at: datetime


class TelegramLoginExchangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge: str = Field(min_length=20, max_length=255)


class TelegramLoginExchangeData(BaseModel):
    customer: CustomerData
    expires_at: datetime


class TelegramProofInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge: str = Field(min_length=20, max_length=255)
    telegram_user_id: int = Field(gt=0)
    telegram_username: str | None = Field(default=None, max_length=64)
    bot_key: str = Field(min_length=1, max_length=100)


class TelegramLoginStatusData(BaseModel):
    status: str
    expires_at: datetime
