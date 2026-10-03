from typing import Literal

from pydantic import BaseModel, Field, field_validator


class MembershipRevokeRequest(BaseModel):
    confirmation: Literal["REVOKE"]

    reason: str = Field(
        min_length=3,
        max_length=500,
    )
    owner_password: str

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        clean = value.strip()

        if len(clean) < 3:
            raise ValueError(
                "Reason minimal 3 karakter."
            )

        return clean


class MembershipRevokeResult(BaseModel):
    user_id: int
    package_id: int

    package_name: str | None

    entitlement_ids: list[int]
    entitlements_revoked: int

    member_link_ids: list[int]
    member_links_deactivated: int

    telegram_action_performed: bool

    message: str


class MembershipRestoreRequest(BaseModel):
    confirmation: Literal["RESTORE"]

    reason: str = Field(
        min_length=3,
        max_length=500,
    )
    owner_password: str

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        clean = value.strip()

        if len(clean) < 3:
            raise ValueError(
                "Reason minimal 3 karakter."
            )

        return clean


class MembershipRestoreResult(BaseModel):
    user_id: int
    package_id: int

    package_name: str | None

    entitlement_ids: list[int]
    entitlements_restored: int

    member_link_ids: list[int]
    member_links_restored: int

    telegram_action_performed: bool

    message: str
