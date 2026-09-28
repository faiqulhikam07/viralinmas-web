from datetime import datetime

from pydantic import BaseModel, Field

from app.models import BotProvisioningJobState


class BotProvisioningJobCreate(BaseModel):
    entitlement_reference: str = Field(min_length=1, max_length=32)
    release_id: int | None = Field(default=None, gt=0)


class BotProvisioningJobData(BaseModel):
    job_reference: str
    rental_entitlement_id: int
    entitlement_reference: str
    customer_id: int
    product_id: int
    plan_id: int
    offer_id: int
    bot_definition_id: int
    definition_key: str
    selected_release_id: int
    selected_release_version: str
    bot_instance_id: int | None
    state: BotProvisioningJobState
    attempt_count: int
    last_error_code: str | None
    requested_by_admin_id: int
    created_at: datetime
    updated_at: datetime
    reused: bool = False


class BotProvisioningJobCancelData(BaseModel):
    job_reference: str
    state: BotProvisioningJobState
    changed: bool
