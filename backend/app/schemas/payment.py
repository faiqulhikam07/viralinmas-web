from datetime import datetime

from pydantic import BaseModel


class PaymentSummary(BaseModel):
    users_total: int
    transactions_total: int
    transactions_pending: int
    transactions_processing: int
    transactions_approved: int
    revenue_approved: int
    packages_total: int
    packages_visible: int
    entitlements_active: int
    member_links_active: int
    manual_claims_pending: int


class PaymentUserData(BaseModel):
    user_id: int
    first_name: str | None
    username: str | None
    join_date: datetime | None
    last_active: datetime | None


class TransactionItemData(BaseModel):
    id: int
    transaction_code: str
    package_id: int
    package_name_snapshot: str
    package_price_snapshot: int | None
    created_at: datetime | None


class PaymentTransactionData(BaseModel):
    id: int
    user_id: int | None
    package_type: str | None
    package_label: str | None
    harga_bayar: int | None
    promo_used: str | None
    status: str | None
    created_at: datetime | None
    transaction_code: str | None
    source: str | None
    created_by: int | None


class PaymentTransactionDetail(PaymentTransactionData):
    items: list[TransactionItemData]


class VipPackageData(BaseModel):
    id: int
    nama: str | None
    harga: int | None
    duration_days: int | None
    group_id: int | None
    banner_file_id: str | None
    caption: str | None
    is_visible: int | None


class VipEntitlementData(BaseModel):
    id: int
    user_id: int
    package_id: int
    source: str
    source_ref: str | None
    status: str
    approved_by: int | None
    note: str | None
    expires_at: datetime | None
    is_active: bool
    is_expired: bool
    created_at: datetime | None
    updated_at: datetime | None


class MemberLinkData(BaseModel):
    id: int
    user_id: int | None
    username: str | None
    chat_id: int | None
    group_name: str | None
    status: str | None
    promo: str | None
    join_date: datetime | None
    transaction_code: str | None
    package_id: int | None


class ManualClaimData(BaseModel):
    claim_code: str
    package_id: int
    package_name_snapshot: str
    amount: int
    owner_id: int
    customer_note: str | None
    status: str
    claimed_user_id: int | None
    transaction_code: str | None
    created_at: datetime | None
    updated_at: datetime | None