from datetime import datetime

from pydantic import BaseModel

from app.models import CommercePaymentStatus


class PaymentData(BaseModel):
    id: int
    payment_reference: str
    order_id: int
    order_reference: str
    provider_code: str
    provider_payment_id: str | None
    amount: int
    currency: str
    status: CommercePaymentStatus
    expires_at: datetime | None
    paid_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
