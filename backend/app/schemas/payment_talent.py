from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class PaymentTalentData(BaseModel):
    id: int
    nama: str
    vs_enabled: bool
    created_at: datetime
    updated_at: datetime


class PaymentTalentCreateRequest(BaseModel):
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


class PaymentTalentUpdateRequest(BaseModel):
    nama: str = Field(min_length=1, max_length=200)
    vs_enabled: bool

    @field_validator("nama")
    @classmethod
    def normalize_nama(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Nama talent wajib diisi.")
        return clean
