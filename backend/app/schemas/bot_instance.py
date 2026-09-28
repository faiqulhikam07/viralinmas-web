import enum
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

_KEY_PATTERN = r"^[a-z0-9]+(?:[_-][a-z0-9]+)*$"

class BotInstanceOwnership(str, enum.Enum):
    CUSTOMER = "customer"
    INTERNAL = "internal"

class BotInstanceReleaseState(str, enum.Enum):
    UNASSIGNED = "UNASSIGNED"
    CURRENT = "CURRENT"
    NON_CURRENT = "NON_CURRENT"
    INACTIVE_SELECTED = "INACTIVE_SELECTED"

class BotInstanceCreate(BaseModel):
    instance_key: str = Field(min_length=1, max_length=100, pattern=_KEY_PATTERN)
    definition_id: int = Field(gt=0)
    release_id: int | None = Field(default=None, gt=0)
    ownership: BotInstanceOwnership
    customer_id: int | None = Field(default=None, gt=0)

    @field_validator("instance_key")
    @classmethod
    def _strip_instance_key(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def _validate_ownership_customer(self) -> "BotInstanceCreate":
        if self.ownership == BotInstanceOwnership.CUSTOMER:
            if self.customer_id is None:
                raise ValueError("customer_id wajib diisi ketika ownership=customer.")
        elif self.ownership == BotInstanceOwnership.INTERNAL:
            if self.customer_id is not None:
                raise ValueError("customer_id harus null ketika ownership=internal.")
        return self

class BotInstanceUpdate(BaseModel):
    is_active: bool

class BotInstanceRentalCreate(BaseModel):
    rental_entitlement_id: int = Field(gt=0)
    definition_id: int = Field(gt=0)
    release_id: int | None = Field(default=None, gt=0)
    instance_key: str = Field(min_length=1, max_length=100, pattern=_KEY_PATTERN)

    @field_validator("instance_key")
    @classmethod
    def _strip_instance_key(cls, value: str) -> str:
        return value.strip()

class BotInstanceReleaseAssign(BaseModel):
    release_id: int = Field(gt=0)

class BotInstanceData(BaseModel):
    id: int
    instance_key: str
    definition_id: int
    definition_key: str
    release_id: int | None
    release_version: str | None
    rental_entitlement_id: int | None
    rental_entitlement_reference: str | None
    rental_entitlement_starts_at: datetime | None
    rental_entitlement_expires_at: datetime | None
    rental_entitlement_effective_status: str | None
    selected_release_active: bool | None
    current_release_id: int | None
    current_release_version: str | None
    release_state: BotInstanceReleaseState
    ownership: BotInstanceOwnership
    customer_id: int | None
    customer_telegram_user_id: int | None
    customer_telegram_username: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

class BotInstanceListFilter(BaseModel):
    ownership: BotInstanceOwnership | None = None
    customer_id: int | None = Field(default=None, gt=0)
    definition_id: int | None = Field(default=None, gt=0)
    is_active: bool | None = None

class BotInstanceLifecycleData(BaseModel):
    id: int
    is_active: bool
    changed: bool

class BotInstanceReleaseAssignmentData(BaseModel):
    id: int
    release_id: int
    release_version: str
    changed: bool

class BotInstanceReleaseHistoryData(BaseModel):
    id: int
    bot_instance_id: int
    definition_id: int
    from_release_id: int | None
    from_release_version: str | None
    to_release_id: int | None
    to_release_version: str | None
    changed_by_admin_id: int
    created_at: datetime