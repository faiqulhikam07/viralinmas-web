from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PaymentTalentData(BaseModel):
    id: int
    nama: str
    vs_enabled: bool
    created_at: datetime
    updated_at: datetime


class PaymentTalentCreatePayload(BaseModel):
    id: int = Field(gt=0)
    nama: str = Field(min_length=1, max_length=200)
    vs_enabled: bool = True

    @field_validator("nama")
    @classmethod
    def normalize_nama(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Nama talent wajib diisi.")
        return clean


class PaymentTalentUpdatePayload(BaseModel):
    nama: str = Field(min_length=1, max_length=200)
    vs_enabled: bool

    @field_validator("nama")
    @classmethod
    def normalize_nama(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Nama talent wajib diisi.")
        return clean


class PaymentTalentCreateRequest(
    PaymentTalentCreatePayload
):
    owner_password: str


class PaymentTalentUpdateRequest(
    PaymentTalentUpdatePayload
):
    owner_password: str


class PaymentTalentDeleteRequest(BaseModel):
    confirmation: Literal["HAPUS"]
    owner_password: str
