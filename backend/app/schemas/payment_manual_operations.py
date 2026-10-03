import re

from pydantic import BaseModel, Field, field_validator

from app.schemas.payment import ManualClaimData, PaymentTransactionData
from app.schemas.payment_transaction_decision import PaymentTransactionDecisionAction


REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]+$")


class ManualOperationRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=120)
    owner_password: str

    @field_validator("request_id")
    @classmethod
    def normalize_request_id(cls, value: str) -> str:
        normalized = value.strip()
        if not REQUEST_ID_PATTERN.fullmatch(normalized):
            raise ValueError(
                "request_id hanya boleh berisi huruf, angka, titik, "
                "underscore, titik dua, dan tanda minus."
            )
        return normalized


class ManualSaleRequest(ManualOperationRequest):
    user_id: int = Field(gt=0)
    package_id: int = Field(gt=0)
    amount: int = Field(ge=0)
    owner_note: str | None = Field(default=None, max_length=500)
    proof_file_id: str | None = Field(default=None, max_length=500)


class ManualClaimCreateRequest(ManualOperationRequest):
    package_id: int = Field(gt=0)
    amount: int = Field(ge=0)
    customer_note: str | None = Field(default=None, max_length=500)


class ManualClaimRedeemRequest(ManualOperationRequest):
    user_id: int = Field(gt=0)
    owner_note: str | None = Field(default=None, max_length=500)


class ManualSaleResult(BaseModel):
    request_id: str
    replayed: bool
    transaction: PaymentTransactionData
    action: PaymentTransactionDecisionAction


class ManualClaimCreateResult(BaseModel):
    request_id: str
    replayed: bool
    claim: ManualClaimData


class ManualClaimRedeemResult(BaseModel):
    request_id: str
    replayed: bool
    claim: ManualClaimData
    transaction: PaymentTransactionData
    action: PaymentTransactionDecisionAction
