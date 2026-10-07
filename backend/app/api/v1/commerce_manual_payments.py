from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.customer_session import get_current_customer
from app.auth.rbac import require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import AdminUser, CommerceManualPayment, CommercePayment, Customer
from app.schemas.common import ApiResponse
from app.services import commerce_manual_payment_service as service
from app.services.public_checkout_service import PublicCheckoutNotFoundError

router = APIRouter(tags=["commerce-manual-payments"])


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    owner_password: str = Field(min_length=1)
    reason: str = Field(min_length=3, max_length=500)


def _data(db: Session, record: CommerceManualPayment) -> dict:
    payment = db.get(CommercePayment, record.payment_id)
    return {
        "payment_reference": payment.payment_reference,
        "order_id": payment.order_id,
        "method": record.method,
        "payment_status": payment.status.value,
        "review_status": record.review_status,
        "proof_available": record.proof_content is not None,
        "proof_sha256": record.proof_sha256,
        "submitted_at": record.submitted_at,
        "decided_at": record.decided_at,
        "decision_reason": record.decision_reason,
    }


@router.post("/customer/payments/{reference}/proof", response_model=ApiResponse[dict])
async def upload_proof(
    reference: str, request: Request,
    db: Session = Depends(get_db), customer: Customer = Depends(get_current_customer),
):
    mime = request.headers.get("content-type", "").split(";", 1)[0].lower().strip()
    if mime not in {"image/png", "image/jpeg", "application/pdf"}:
        raise HTTPException(status_code=415, detail="Bukti harus PNG, JPEG, atau PDF.")
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > service.MAX_PROOF_BYTES:
            raise HTTPException(status_code=413, detail="Bukti maksimal 2 MB.")
    try:
        service.submit_proof(db, customer_id=customer.id, reference=reference,
                             content=bytes(content), mime=mime)
    except PublicCheckoutNotFoundError:
        raise HTTPException(status_code=404, detail="Payment tidak ditemukan.") from None
    except service.ManualPaymentConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return ApiResponse(data={"review_status": "REVIEW"})


@router.get("/commerce/manual-payments", response_model=ApiResponse[list[dict]])
def review_queue(
    db: Session = Depends(get_db), owner: AdminUser = Depends(require_owner),
):
    records = db.scalars(select(CommerceManualPayment).where(
        CommerceManualPayment.review_status == "REVIEW").order_by(CommerceManualPayment.id.desc())).all()
    return ApiResponse(data=[_data(db, record) for record in records])


def _record(db: Session, reference: str) -> CommerceManualPayment:
    payment = db.scalar(select(CommercePayment).where(CommercePayment.payment_reference == reference))
    record = service.manual_record(db, payment.id) if payment else None
    if record is None:
        raise HTTPException(status_code=404, detail="Payment tidak ditemukan.")
    return record


@router.get("/commerce/manual-payments/{reference}/proof", response_model=None)
def review_proof(
    reference: str, db: Session = Depends(get_db), owner: AdminUser = Depends(require_owner),
):
    record = _record(db, reference)
    if record.proof_content is None or record.proof_mime is None:
        raise HTTPException(status_code=404, detail="Bukti tidak ditemukan.")
    extension = {"image/png": "png", "image/jpeg": "jpg", "application/pdf": "pdf"}.get(record.proof_mime, "bin")
    return Response(content=record.proof_content, media_type=record.proof_mime,
                    headers={"Cache-Control": "private, no-store",
                             "X-Content-Type-Options": "nosniff",
                             "Content-Disposition": f'attachment; filename="commerce-proof.{extension}"'})


@router.get("/commerce/manual-payments/{reference}", response_model=ApiResponse[dict])
def review_detail(
    reference: str, db: Session = Depends(get_db), owner: AdminUser = Depends(require_owner),
):
    return ApiResponse(data=_data(db, _record(db, reference)))


@router.post("/commerce/manual-payments/{reference}/approve", response_model=ApiResponse[dict])
def approve(
    reference: str, payload: Decision, request: Request,
    db: Session = Depends(get_db), owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(db=db, owner=owner, owner_password=payload.owner_password, request=request)
    try:
        return ApiResponse(data=_data(db, service.decide(db, reference=reference, owner=owner,
                                                         approve=True, reason=payload.reason)))
    except PublicCheckoutNotFoundError:
        raise HTTPException(status_code=404, detail="Payment tidak ditemukan.") from None
    except service.ManualPaymentConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.post("/commerce/manual-payments/{reference}/reject", response_model=ApiResponse[dict])
def reject(
    reference: str, payload: Decision, request: Request,
    db: Session = Depends(get_db), owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(db=db, owner=owner, owner_password=payload.owner_password, request=request)
    try:
        return ApiResponse(data=_data(db, service.decide(db, reference=reference, owner=owner,
                                                         approve=False, reason=payload.reason)))
    except PublicCheckoutNotFoundError:
        raise HTTPException(status_code=404, detail="Payment tidak ditemukan.") from None
    except service.ManualPaymentConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
