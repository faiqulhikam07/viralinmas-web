"""Global Commerce manual methods. Separate from Payment Bot operational settings."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.services.commerce_global_payment_settings_service import (
    GlobalPaymentSettingsConflict, settings_data, update_settings,
)

router = APIRouter(prefix="/commerce/payment-methods", tags=["commerce-payment-methods"])


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    qris_enabled: bool
    dana_enabled: bool
    confirmation: str = Field(pattern="^UBAH$")
    reason: str = Field(min_length=3, max_length=500)
    owner_password: str = Field(min_length=1)

    @field_validator("reason")
    @classmethod
    def _reason_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Alasan minimal 3 karakter.")
        return cleaned


@router.get("", response_model=ApiResponse[dict])
def get_global_payment_settings(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    return ApiResponse(data=settings_data(db))


@router.put("", response_model=ApiResponse[dict])
def put_global_payment_settings(
    payload: SettingsUpdate, request: Request,
    db: Session = Depends(get_db), owner: AdminUser = Depends(require_owner),
):
    # Authentication is checked before any target read or mutation.
    require_fresh_owner_password(
        db=db, owner=owner, owner_password=payload.owner_password, request=request,
    )
    try:
        return ApiResponse(data=update_settings(
            db, owner=owner, qris_enabled=payload.qris_enabled,
            dana_enabled=payload.dana_enabled, reason=payload.reason,
        ))
    except GlobalPaymentSettingsConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
