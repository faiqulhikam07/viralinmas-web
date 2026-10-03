from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PaymentTransactionApproveRequest(BaseModel):
    confirmation: Literal["APPROVE"]
    owner_password: str


class PaymentTransactionRejectRequest(BaseModel):
    confirmation: Literal["REJECT"]
    reason: str = Field(min_length=3, max_length=500)
    owner_password: str

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        return value.strip()


class PaymentTransactionDecisionReadiness(BaseModel):
    transaction_id: int
    transaction_code: str | None
    status: str | None
    package_type: str | None
    item_count: int
    package_ids: list[int]
    can_approve: bool
    can_reject: bool
    approve_blockers: list[str]
    reject_blockers: list[str]
    active_action_id: int | None = None
    active_action_status: str | None = None
    active_action_decision: str | None = None
    execution_mode: Literal["worker_gated"] = "worker_gated"


class PaymentTransactionDecisionAction(BaseModel):
    action_id: int
    action_type: str
    action_status: str
    decision: Literal["approve", "reject"]
    transaction_id: int
    transaction_code: str
    user_id: int
    environment: str
    execution_enabled: bool
    worker_ready: bool
    reason: str | None = None
