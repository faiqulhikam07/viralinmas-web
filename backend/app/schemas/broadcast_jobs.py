from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)


# READ contract (PAY-022).
#
# Nilai legacy `pending` dan `package` tetap diterima di sini supaya
# historical broadcast job dan recipient snapshot lama tetap dapat
# dibaca, diserialisasi, dan di-dispatch tanpa error. Nilai ini TIDAK
# boleh dihapus tanpa migrasi destruktif, dan migrations/constraint
# database sengaja tetap menerimanya.
BroadcastAudienceValue = Literal[
    "all_users",
    "active_members",
    "pending",
    "package",
]


# WRITE contract (PAY-022).
#
# Hanya dua audience ini yang ditawarkan untuk NEW broadcast job.
# `pending` dan `package` ditolak di boundary API (422) dan tidak lagi
# muncul di form WEB. Kontrak Telegram Bot @ 93281f3 hanya mengizinkan
# target `all` dan `vip` untuk audience berbasis user.
BroadcastPlanAudienceValue = Literal[
    "all_users",
    "active_members",
]

BroadcastJobStatusValue = Literal[
    "planned",
    "processing",
    "completed",
    "failed",
    "cancelled",
]


class BroadcastJobData(BaseModel):
    id: int
    template_id: int

    audience: BroadcastAudienceValue
    audience_package_id: int | None = None
    status: BroadcastJobStatusValue

    template_name: str
    media_type: str

    target_count: int
    sent_count: int
    failed_count: int
    skipped_count: int

    created_by: int | None
    execution_requested_by: int | None
    reason: str

    created_at: datetime
    execution_requested_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None


class BroadcastJobPlanRequest(BaseModel):
    template_id: int = Field(
        gt=0,
    )

    audience: BroadcastPlanAudienceValue

    # Field legacy: audience `package` tidak lagi bagian dari write
    # contract, jadi nilai ini selalu dinormalisasi ke None. Field tetap
    # ada supaya klien lama tidak menerima error bentuk request.
    audience_package_id: int | None = None

    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    idempotency_key: str = Field(
        min_length=8,
        max_length=100,
    )

    confirmation: str

    @model_validator(mode="after")
    def normalize_legacy_package_id(self):
        self.audience_package_id = None

        return self

    @field_validator(
        "reason",
        "idempotency_key",
    )
    @classmethod
    def normalize_required(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if not clean:
            raise ValueError(
                "Field wajib diisi."
            )

        return clean

    @field_validator("reason")
    @classmethod
    def validate_reason_length(
        cls,
        value: str,
    ) -> str:
        if len(value.strip()) < 3:
            raise ValueError(
                "Reason minimal 3 karakter."
            )

        return value.strip()

    @field_validator("idempotency_key")
    @classmethod
    def validate_key_length(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if len(clean) < 8:
            raise ValueError(
                "Idempotency key minimal "
                "8 karakter."
            )

        return clean

    @field_validator("confirmation")
    @classmethod
    def validate_confirmation(
        cls,
        value: str,
    ) -> str:
        if (
            value.strip().upper()
            != "PLAN"
        ):
            raise ValueError(
                "Confirmation harus PLAN."
            )

        return "PLAN"


class BroadcastJobCancelRequest(
    BaseModel
):
    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    confirmation: str

    @field_validator("reason")
    @classmethod
    def normalize_reason(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if len(clean) < 3:
            raise ValueError(
                "Reason minimal 3 karakter."
            )

        return clean

    @field_validator("confirmation")
    @classmethod
    def validate_confirmation(
        cls,
        value: str,
    ) -> str:
        if (
            value.strip().upper()
            != "CANCEL"
        ):
            raise ValueError(
                "Confirmation harus CANCEL."
            )

        return "CANCEL"


class BroadcastJobDispatchRequest(BaseModel):
    reason: str = Field(
        min_length=3,
        max_length=500,
    )

    confirmation: str

    @field_validator("reason")
    @classmethod
    def normalize_reason(
        cls,
        value: str,
    ) -> str:
        clean = value.strip()

        if len(clean) < 3:
            raise ValueError(
                "Reason minimal 3 karakter."
            )

        return clean

    @field_validator("confirmation")
    @classmethod
    def validate_confirmation(
        cls,
        value: str,
    ) -> str:
        if (
            value.strip().upper()
            != "SEND"
        ):
            raise ValueError(
                "Confirmation harus SEND."
            )

        return "SEND"
