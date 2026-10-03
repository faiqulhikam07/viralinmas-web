import hashlib
import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import (
    CustomerTelegramLoginRequest,
)
from app.schemas.common import ApiResponse
from app.schemas.customer_auth import TelegramProofInput
from app.services.customer_telegram_login_service import (
    CustomerTelegramLoginRequestConflictError,
    CustomerTelegramLoginRequestExpiredError,
    CustomerTelegramLoginRequestNotFoundError,
)
from app.services.customer_telegram_proof_service import (
    CustomerTelegramProofError,
    accept_customer_telegram_proof,
    validate_proof_headers,
)
from app.services.customer_telegram_rate_limit import (
    RATE_LIMITED_DETAIL,
    CustomerTelegramRateLimitedError,
    charge_login_proof_budget,
)


router = APIRouter(prefix="/internal/customer-auth/telegram", tags=["internal-customer-auth"])


@router.post("/proofs", response_model=ApiResponse[dict[str, str]])
async def accept_proof(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    key_id: str | None = Header(default=None, alias="X-Viralinmas-Key-Id"),
    issued_at: str | None = Header(default=None, alias="X-Viralinmas-Timestamp"),
    event_id: str | None = Header(default=None, alias="X-Viralinmas-Event-Id"),
    signature: str | None = Header(default=None, alias="X-Viralinmas-Signature"),
) -> ApiResponse[dict[str, str]]:
    response.headers["Cache-Control"] = "no-store"
    raw_body = await request.body()
    if not all((key_id, issued_at, event_id, signature)):
        raise HTTPException(status_code=401, detail="Invalid proof authentication.")
    try:
        # Charged on the presented credential identity before the signature is
        # verified, so unsigned/invalid-signature floods are also bounded.
        charge_login_proof_budget(
            db,
            ip_address=request.client.host if request.client else None,
            key_id=key_id,
        )
        validate_proof_headers(
            method=request.method,
            path=request.url.path,
            raw_body=raw_body,
            key_id=key_id,
            issued_at=issued_at,
            event_id=event_id,
            signature=signature,
        )
        payload = TelegramProofInput.model_validate_json(raw_body)
        payload_hash = hashlib.sha256(raw_body).hexdigest()
        verified = accept_customer_telegram_proof(
            db,
            challenge=payload.challenge,
            telegram_user_id=payload.telegram_user_id,
            telegram_username=payload.telegram_username,
            bot_key=payload.bot_key,
            key_id=key_id,
            event_id=event_id,
            payload_hash=payload_hash,
        )
        db.commit()
    except CustomerTelegramRateLimitedError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=RATE_LIMITED_DETAIL,
        ) from exc
    except CustomerTelegramProofError as exc:
        db.rollback()
        code = 503 if "not configured" in str(exc).lower() else 401
        if "bot identity" in str(exc).lower():
            code = 403
        if "replay conflict" in str(exc).lower():
            code = 409
        raise HTTPException(status_code=code, detail="Proof tidak diterima.") from exc
    except CustomerTelegramLoginRequestNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="Login request tidak ditemukan.") from exc
    except CustomerTelegramLoginRequestExpiredError as exc:
        db.rollback()
        raise HTTPException(status_code=410, detail="Login request sudah kedaluwarsa.") from exc
    except CustomerTelegramLoginRequestConflictError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Login request tidak dapat diverifikasi.") from exc
    except (ValueError, json.JSONDecodeError) as exc:
        db.rollback()
        raise HTTPException(status_code=401, detail="Invalid proof payload.") from exc
    return ApiResponse(data={"status": verified.status.value})