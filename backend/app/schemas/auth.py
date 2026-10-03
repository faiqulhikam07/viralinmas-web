from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.admin import AdminPermissionValue


class LoginRequest(BaseModel):
    # Backward-compatible field name: accepts username or verified email.
    username: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=255)


class AuthUser(BaseModel):
    id: int
    username: str
    role: Literal["OWNER", "ADMIN"]
    permissions: list[AdminPermissionValue] = Field(default_factory=list)
    email: Optional[str] = None
    email_verified: bool = False


class LoginData(BaseModel):
    user: AuthUser
    expires_at: datetime


class OwnerEmailVerificationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    # Do not length-validate current OWNER password in Pydantic; validation
    # errors can echo rejected input. The verifier returns one generic 403.
    owner_password: str


class AuthTokenRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=12, max_length=255)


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
