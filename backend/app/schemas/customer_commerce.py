from datetime import datetime

from pydantic import BaseModel, Field

from app.models import CommerceOrderStatus, CommercePaymentStatus


class CustomerOrderItemData(BaseModel):
    product_slug: str
    plan_slug: str
    offer_slug: str
    product_name: str
    plan_name: str
    offer_name: str
    offer_type: str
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
