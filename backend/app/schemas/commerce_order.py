from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models import CommerceOrderStatus


class OrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    plan_id: int = Field(gt=0)
    offer_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=10000)
    unit_amount: int = Field(gt=0, le=10**15)


class OrderCreate(BaseModel):
    customer_id: int = Field(gt=0)
    request_id: str = Field(min_length=1, max_length=128)
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)

    @field_validator("request_id")
    @classmethod
    def _request_id_trimmed(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("request_id tidak boleh kosong.")
        return cleaned


class OrderTransitionRequest(BaseModel):
    owner_password: str


class OrderCustomerSummary(BaseModel):
    id: int
    telegram_user_id: int
    telegram_username: str | None


class OrderItemData(BaseModel):
    id: int
    product_id: int
    plan_id: int
    offer_id: int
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


class OrderData(BaseModel):
    id: int
    order_reference: str
    customer: OrderCustomerSummary
    status: CommerceOrderStatus
    currency: str
    subtotal_amount: int
    total_amount: int
    submitted_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemData] = Field(default_factory=list)


class OrderCreateData(BaseModel):
    order: OrderData
    replayed: bool
