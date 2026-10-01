from datetime import datetime
from typing import Literal, Optional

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


class AdminSessionInfo(BaseModel):
    id: int
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    expires_at: datetime
    last_seen_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime
    is_current: bool = False


class AdminSessionsData(BaseModel):
    sessions: list[AdminSessionInfo]
    current_session_id: Optional[int] = None


class RevokeSessionRequest(BaseModel):
    session_id: int