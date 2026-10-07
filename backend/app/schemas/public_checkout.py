from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import CommerceOrderStatus, CommercePaymentStatus


class PublicCheckoutCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_slug: str = Field(min_length=1, max_length=100)
    offer_slug: str = Field(min_length=1, max_length=140)
    request_id: str = Field(min_length=8, max_length=64)

    @field_validator("product_slug", "offer_slug", "request_id")
    @classmethod
    def _trimmed(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Nilai tidak boleh kosong.")
        return cleaned


class ManualCheckoutCreate(PublicCheckoutCreate):
    method: str = Field(pattern="^(QRIS|DANA)$")


class PublicCheckoutItemData(BaseModel):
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


class PublicCheckoutData(BaseModel):
    order_reference: str
    order_status: CommerceOrderStatus
    payment_reference: str
    payment_status: CommercePaymentStatus
    provider_code: str
    currency: str
    total_amount: int
    checkout_url: str | None
    expires_at: datetime | None
    paid_at: datetime | None
    item: PublicCheckoutItemData
    replayed: bool = False
    manual_instructions: str | None = None
    manual_qris_image_url: str | None = None
    manual_review_status: str | None = None