from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


AdminPermissionValue = Literal[
    "audit.read",
    "bots.read",
    "customers.read",
    "dashboard.read",
    "analytics.read",
    "operations.read",
    "payment.read",
    "commerce.read",
    "catalog.read",
    "bot_definitions.read",
    "bot_instances.read",
    "support.read",
    "transactions.read",
]


class AdminData(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool
    admin_status: str = "ACTIVE"
    email: str | None = None
    email_verified: bool = False
    permissions: list[AdminPermissionValue] = Field(default_factory=list)
    created_at: datetime


class AdminCreate(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=255)
    # Do not attach Pydantic length constraints to the current OWNER password.
    # Validation-error payloads can echo rejected input values; the verifier
    # handles arbitrary wrong credentials with one generic 403 instead.
    owner_password: str


class AdminUpdate(BaseModel):
    is_active: bool
    owner_password: str


class AdminPermissionUpdate(BaseModel):
    permissions: list[AdminPermissionValue] = Field(default_factory=list)
    owner_password: str


class AdminInviteRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=320)
    owner_password: str


class AdminApproveRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)


class AdminActivateRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=12, max_length=255)
