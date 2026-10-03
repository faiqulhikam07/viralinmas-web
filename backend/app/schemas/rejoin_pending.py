from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class RejoinPendingData(BaseModel):
    package_id: int | None = None
    status: str = "pending"
    reason: str | None = None
    requested_at: str | None = None
    selected_pkgs: list[int] = Field(default_factory=list)
    owner_selected_pkgs: list[int] = Field(default_factory=list)
    eligible_package_ids: list[int] = Field(default_factory=list)
    request_source: str | None = None
    request_code: str | None = None
    photo_id: str | None = None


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
    package_names: list[str] = Field(default_factory=list)
    package_group_ids: list[int] = Field(default_factory=list)
    user_blocked: bool
    current_entitlement_statuses: dict[int, str] = Field(default_factory=dict)
    current_entitlement_active_map: dict[int, bool] = Field(default_factory=dict)
    has_existing_personal_invites: dict[int, bool] = Field(default_factory=dict)
    existing_invite_valid_map: dict[int, bool] = Field(default_factory=dict)
    # Legacy single-package fields for backward compatibility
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
    owner_password: str


class RejoinPendingRejectRequest(BaseModel):
    confirmation: Literal["REJECT"]
    reason: str = Field(min_length=3, max_length=500)
    owner_password: str

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        return value.strip()


class RejoinPendingActionResult(BaseModel):
    user_id: int
    decision: Literal["approve", "reject"]
    status: str
    message: str
    # New multi-package fields
    personal_invite_link_ids: list[int] = Field(default_factory=list)
    telegram_action_ids: list[int] = Field(default_factory=list)
    link_reused_map: dict[int, bool] = Field(default_factory=dict)
    # Legacy single-package fields for backward compatibility
    personal_invite_link_id: int | None = None
    telegram_action_id: int | None = None
    link_reused: bool = False