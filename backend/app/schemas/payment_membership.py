from datetime import datetime

from pydantic import BaseModel


class MembershipEntitlementData(BaseModel):
    id: int
    package_id: int
    package_name: str | None

    source: str
    source_ref: str | None
    status: str

    expires_at: datetime | None
    is_active: bool
    is_expired: bool

    approved_by: int | None
    note: str | None

    created_at: datetime | None
    updated_at: datetime | None


class MembershipLinkData(BaseModel):
    id: int

    package_id: int | None
    package_name: str | None

    group_name: str | None
    chat_id: int | None

    status: str | None
    promo: str | None

    transaction_code: str | None
    join_date: datetime | None


class MembershipUserData(BaseModel):
    user_id: int

    user_exists: bool

    first_name: str | None
    username: str | None

    join_date: datetime | None
    last_active: datetime | None


class PaymentMembershipData(BaseModel):
    user: MembershipUserData

    entitlements_total: int
    entitlements_active: int

    member_links_total: int
    member_links_active: int

    package_ids: list[int]

    entitlements: list[
        MembershipEntitlementData
    ]

    member_links: list[
        MembershipLinkData
    ]


class PaymentMembershipSummaryData(BaseModel):
    active_entitlements: int
    active_member_links: int

    entitlement_users: int

    orphan_entitlement_users: int

    note: str


class MembershipRevokePreviewData(BaseModel):
    user_id: int
    package_id: int

    package_name: str | None
    package_group_id: int | None

    user_exists: bool

    active_entitlement_ids: list[int]
    active_entitlements_count: int

    active_member_link_ids: list[int]
    active_member_links_count: int

    can_revoke: bool

    warning: str


class MembershipRestorePreviewData(BaseModel):
    user_id: int
    package_id: int

    package_name: str | None
    package_group_id: int | None

    user_exists: bool

    revoked_entitlement_ids: list[int]
    revoked_entitlements_count: int

    expired_entitlement_ids: list[int]
    expired_entitlements_count: int

    inactive_member_link_ids: list[int]
    inactive_member_links_count: int

    has_active_entitlement: bool
    has_active_member_link: bool

    conflict_member_link_ids: list[int]

    can_restore: bool

    warning: str