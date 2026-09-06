from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=255)


class AuthUser(BaseModel):
    id: int
    username: str
    role: Literal["OWNER", "ADMIN"]


class LoginData(BaseModel):
    user: AuthUser
    expires_at: datetime