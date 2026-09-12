from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class RejoinPendingData(BaseModel):
    package_id: int | None = None
    status: str
    reason: str | None = None
    requested_at: str | None = None


class RejoinPendingItem(BaseModel):
    user_id: int
    data: RejoinPendingData
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RejoinPendingListData(BaseModel):
    items: list[RejoinPendingItem]
    total: int


class RejoinPendingDetailData(BaseModel):
    user_id: int
    data: RejoinPendingData
    package_exists: bool
    package_name: str | None = None
    package_group_id: int | None = None
    user_blocked: bool
    current_entitlement_status: str | None = None
    current_entitlement_active: bool = False
    has_existing_personal_invite: bool = False
    existing_invite_valid: bool = False
    can_approve: bool = False
    can_reject: bool = False
    blockers: list[str]
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RejoinPendingApproveRequest(BaseModel):
    confirmation: Literal["APPROVE"]


class RejoinPendingRejectRequest(BaseModel):
    confirmation: Literal["REJECT"]
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        return value.strip()


class RejoinPendingActionResult(BaseModel):
    user_id: int
    decision: Literal["approve", "reject"]
    status: str
    message: str
    personal_invite_link_id: int | None = None
    telegram_action_id: int | None = None
    link_reused: bool = False
