from typing import Any

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)

from app.models import CapabilityAvailability, ProductOfferType


def _strip(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip()
    return value


def _non_empty(field_name: str, value: str | None) -> str | None:
    if value is None:
        return None
    if not value:
        raise ValueError(f"{field_name} tidak boleh kosong.")
    return value


class CatalogProductCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None)

    @field_validator("slug", "name", "description")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name")
    @classmethod
    def _name_non_empty(cls, value: str) -> str:
        result = _non_empty("name", value)
        assert result is not None
        return result


class CatalogProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None)

    @field_validator("name", "description")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name")
    @classmethod
    def _name_non_empty(cls, value: str | None) -> str | None:
        return _non_empty("name", value)


class CatalogLifecycleUpdate(BaseModel):
    is_active: bool


class CatalogLifecycleUpdateRequest(CatalogLifecycleUpdate):
    owner_password: str


class CatalogPlanCreate(BaseModel):
    product_id: int = Field(gt=0)
    code: str = Field(min_length=1, max_length=50, pattern=r"^[A-Z0-9]+(?:[_-][A-Z0-9]+)*$")
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None)
    sort_order: int = Field(default=0, ge=0, le=1000000)

    @field_validator("code", "slug", "name", "description")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name")
    @classmethod
    def _name_non_empty(cls, value: str) -> str:
        result = _non_empty("name", value)
        assert result is not None
        return result


class CatalogPlanUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None)
    sort_order: int | None = Field(default=None, ge=0, le=1000000)

    @field_validator("name", "description")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name")
    @classmethod
    def _name_non_empty(cls, value: str | None) -> str | None:
        return _non_empty("name", value)


class CatalogCapabilityCreate(BaseModel):
    key: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:[_-][a-z0-9]+)*$")
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None)
    availability: CapabilityAvailability = CapabilityAvailability.AVAILABLE
    is_customer_facing: bool = True

    @field_validator("key", "name", "category", "description")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name", "category")
    @classmethod
    def _text_non_empty(cls, value: str, info) -> str:
        result = _non_empty(info.field_name, value)
        assert result is not None
        return result


class CatalogCapabilityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None)
    availability: CapabilityAvailability | None = Field(default=None)
    is_customer_facing: bool | None = Field(default=None)

    @field_validator("name", "category", "description")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name", "category")
    @classmethod
    def _text_non_empty(cls, value: str | None, info) -> str | None:
        return _non_empty(info.field_name, value)


class CatalogAssignmentCreate(BaseModel):
    capability_id: int = Field(gt=0)
    enabled: bool = True


class CatalogAssignmentUpdate(BaseModel):
    enabled: bool


class CatalogOfferCreate(BaseModel):
    plan_id: int = Field(gt=0)
    slug: str = Field(min_length=1, max_length=140, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name: str = Field(min_length=1, max_length=160)
    offer_type: ProductOfferType
    duration_days: int | None = Field(default=None, gt=0, le=3650)
    price: int | None = Field(default=None, ge=0)

    @field_validator("slug", "name")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name")
    @classmethod
    def _name_non_empty(cls, value: str) -> str:
        result = _non_empty("name", value)
        assert result is not None
        return result


class CatalogOfferUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    duration_days: int | None = Field(default=None, gt=0, le=3650)
    price: int | None = Field(default=None, ge=0)

    @field_validator("name")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("name")
    @classmethod
    def _name_non_empty(cls, value: str | None) -> str | None:
        return _non_empty("name", value)


class CatalogCapabilityRef(BaseModel):
    id: int
    key: str
    name: str
    category: str
    availability: CapabilityAvailability
    is_customer_facing: bool
    is_active: bool
    enabled: bool


class CatalogOfferManageData(BaseModel):
    id: int
    slug: str
    name: str
    offer_type: ProductOfferType
    duration_days: int | None
    price: int | None
    is_active: bool


class CatalogPlanManageData(BaseModel):
    id: int
    product_id: int
    code: str
    slug: str
    name: str
    description: str | None
    sort_order: int
    is_active: bool
    offers: list[CatalogOfferManageData] = Field(default_factory=list)
    capabilities: list[CatalogCapabilityRef] = Field(default_factory=list)


class CatalogProductManageData(BaseModel):
    id: int
    slug: str
    name: str
    description: str | None
    is_active: bool
    plans: list[CatalogPlanManageData] = Field(default_factory=list)


class CatalogCapabilityManageData(BaseModel):
    id: int
    key: str
    name: str
    category: str
    description: str | None
    availability: CapabilityAvailability
    is_customer_facing: bool
    is_active: bool


class CatalogLifecycleData(BaseModel):
    id: int
    is_active: bool
    changed: bool


class CatalogAssignmentData(BaseModel):
    assignment_id: int
    plan_id: int
    capability_id: int
    enabled: bool
    changed: bool


class CatalogProductCreateRequest(CatalogProductCreate):
    owner_password: str


class CatalogProductUpdateRequest(CatalogProductUpdate):
    owner_password: str


class CatalogPlanCreateRequest(CatalogPlanCreate):
    owner_password: str


class CatalogPlanUpdateRequest(CatalogPlanUpdate):
    owner_password: str


class CatalogCapabilityCreateRequest(CatalogCapabilityCreate):
    owner_password: str


class CatalogCapabilityUpdateRequest(CatalogCapabilityUpdate):
    owner_password: str


class CatalogAssignmentCreateRequest(CatalogAssignmentCreate):
    owner_password: str


class CatalogAssignmentUpdateRequest(CatalogAssignmentUpdate):
    owner_password: str


class CatalogOfferCreateRequest(CatalogOfferCreate):
    owner_password: str


class CatalogOfferUpdateRequest(CatalogOfferUpdate):
    owner_password: str
