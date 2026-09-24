from datetime import datetime

from pydantic import BaseModel, Field

from app.models import (
    CommerceOrderStatus,
    CommercePaymentStatus,
    CommercePurchaseStatus,
    RentalEntitlementStatus,
    SourceArtifactReleaseStatus,
    SourceEntitlementStatus,
    SourceEntitlementType,
)


class CustomerOrderItemData(BaseModel):
    product_slug: str
    plan_slug: str
    offer_slug: str
    product_name: str
    plan_name: str
    offer_name: str
    offer_type: str
    duration_days: int | None
    quantity: int
    unit_amount: int
    line_total: int


class CustomerOrderData(BaseModel):
    order_reference: str
    status: CommerceOrderStatus
    currency: str
    subtotal_amount: int
    total_amount: int
    submitted_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    items: list[CustomerOrderItemData] = Field(default_factory=list)


class CustomerPaymentData(BaseModel):
    payment_reference: str
    order_reference: str
    provider_code: str
    amount: int
    currency: str
    status: CommercePaymentStatus
    expires_at: datetime | None
    paid_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime


class CustomerSourceReleaseData(BaseModel):
    release_reference: str
    version: str
    status: SourceArtifactReleaseStatus
    released_at: datetime
    checksum_sha256: str | None
    download_available: bool
    download_url: str | None = None


class CustomerSourceEntitlementData(BaseModel):
    entitlement_reference: str
    purchase_reference: str
    order_reference: str
    product_slug: str
    product_name: str
    plan_slug: str
    plan_name: str
    offer_slug: str
    offer_name: str
    entitlement_type: SourceEntitlementType
    entitlement_status: SourceEntitlementStatus
    purchase_status: CommercePurchaseStatus
    purchased_at: datetime
    granted_at: datetime
    releases: list[CustomerSourceReleaseData] = Field(default_factory=list)


class CustomerRentalEntitlementData(BaseModel):
    entitlement_reference: str
    purchase_reference: str
    order_reference: str
    product_slug: str
    product_name: str
    plan_slug: str
    plan_name: str
    offer_slug: str
    offer_name: str
    entitlement_status: RentalEntitlementStatus
    duration_days: int
    purchased_at: datetime
    starts_at: datetime
    expires_at: datetime
