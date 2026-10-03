from typing import Literal

from pydantic import BaseModel, Field, field_validator


class VipPackageReasonBase(BaseModel):
    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        clean = value.strip()
        if len(clean) < 3:
            raise ValueError("Alasan minimal 3 karakter.")
        return clean


class VipPackageLifecycleUpdate(VipPackageReasonBase):
    retired: bool

    confirmation: Literal["RETIRE"]


class VipPackageLifecycleUpdateRequest(
    VipPackageLifecycleUpdate
):
    owner_password: str


class VipPackageCreate(BaseModel):
    nama: str = Field(
        min_length=1,
        max_length=200,
    )

    harga: int = Field(
        ge=0,
    )

    duration_days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
    )

    group_id: int | None = None
    link: str | None = None
    banner_file_id: str | None = None
    caption: str | None = None

    is_visible: Literal[0, 1] = 1


class VipPackageUpdate(BaseModel):
    nama: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    harga: int | None = Field(
        default=None,
        ge=0,
    )

    duration_days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
    )

    group_id: int | None = None
    link: str | None = None
    banner_file_id: str | None = None
    caption: str | None = None
    is_visible: Literal[0, 1] | None = None


class VipPackageUpdateRequest(VipPackageUpdate):
    owner_password: str


class VipPackageManageData(BaseModel):
    id: int
    nama: str | None
    harga: int | None
    duration_days: int | None
    group_id: int | None
    link: str | None
    banner_file_id: str | None
    caption: str | None
    is_visible: int | None


class VipPackageUsageData(BaseModel):
    package_id: int

    entitlements_total: int
    entitlements_active: int

    member_links_total: int
    member_links_active: int

    transaction_items_total: int

    has_dependencies: bool

    legacy_transaction_note: str


class VipPackageLifecycleData(BaseModel):
    id: int
    retired: bool
    is_visible: int | None
    changed: bool


class VipPackageDeleteRequest(VipPackageReasonBase):
    confirmation: Literal["HAPUS"]


class VipPackageDeleteRequestPayload(
    VipPackageDeleteRequest
):
    owner_password: str


class VipPackageDeleteData(BaseModel):
    deleted: bool
    id: int