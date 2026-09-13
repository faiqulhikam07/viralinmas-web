from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    ManualClaim,
    PaymentTransaction,
    PaymentUser,
    TelegramAction,
    TransactionItem,
    VipPackage,
)
from app.schemas.payment_manual_operations import (
    ManualClaimCreateRequest,
    ManualClaimRedeemRequest,
    ManualSaleRequest,
)
from app.services.payment_transaction_decision_service import (
    decision_idempotency_key,
    queue_transaction_decision,
)


class PaymentManualOperationNotFoundError(Exception):
    pass


class PaymentManualOperationConflictError(Exception):
    pass


@dataclass(frozen=True)
class ManualTransactionResult:
    request_id: str
    replayed: bool
    transaction: PaymentTransaction
    action: TelegramAction
    claim: ManualClaim | None = None


@dataclass(frozen=True)
class ManualClaimCreateResult:
    request_id: str
    replayed: bool
    claim: ManualClaim


def _stable_code(prefix: str, value: str, *, length: int = 24) -> str:
    digest = sha256(value.encode("utf-8")).hexdigest().upper()
    return f"{prefix}-{digest[:length]}"


def _clean_optional(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    return cleaned or None


def _load_user_for_update(db: Session, user_id: int) -> PaymentUser:
    user = db.scalar(
        select(PaymentUser)
        .where(PaymentUser.user_id == user_id)
        .with_for_update()
    )
    if user is None:
        raise PaymentManualOperationNotFoundError(
            "User Payment Bot tidak ditemukan. User harus pernah /start bot."
        )
    return user


def _load_package(db: Session, package_id: int) -> VipPackage:
    package = db.get(VipPackage, package_id)
    if package is None:
        raise PaymentManualOperationNotFoundError("Paket VIP tidak ditemukan.")
    if not (package.nama or "").strip():
        raise PaymentManualOperationConflictError(
            "Paket VIP tidak memiliki nama yang valid."
        )

    # B08B: Enforce is_visible contract for new purchases
    if package.is_visible == 0:
        raise PaymentManualOperationConflictError(
            "Paket tidak tersedia untuk purchase baru. "
            "Package tersembunyi tidak dapat dibeli."
        )

    # B08B: Validate delivery configuration
    has_static_link = bool((package.link or "").strip())
    has_group_id = package.group_id is not None and int(package.group_id) != 0

    if not has_static_link and not has_group_id:
        raise PaymentManualOperationConflictError(
            f"Package ID {package.id} tidak memiliki delivery configuration yang valid. "
            "Package harus memiliki static link atau group_id."
        )

    return package


def _load_action(db: Session, transaction_id: int) -> TelegramAction | None:
    return db.scalar(
        select(TelegramAction).where(
            TelegramAction.idempotency_key
            == decision_idempotency_key(transaction_id, "approve")
        )
    )


def _assert_transaction_matches(
    transaction: PaymentTransaction,
    *,
    user_id: int,
    package: VipPackage,
    amount: int,
) -> None:
    if (
        transaction.user_id != user_id
        or transaction.package_type != "single"
        or transaction.package_label != package.nama
        or transaction.harga_bayar != amount
        or (transaction.source or "").strip() != "manual_owner"
        or transaction.promo_used is not None
    ):
        raise PaymentManualOperationConflictError(
            "request_id sudah digunakan dengan data manual operation yang berbeda."
        )


def _create_transaction(
    db: Session,
    *,
    owner: AdminUser,
    user_id: int,
    package: VipPackage,
    amount: int,
    transaction_code: str,
    proof_file_id: str | None = None,
) -> PaymentTransaction:
    transaction = PaymentTransaction(
        user_id=user_id,
        package_type="single",
        package_label=package.nama,
        harga_bayar=amount,
        promo_used=None,
        status="pending",
        transaction_code=transaction_code,
        source="manual_owner",
        created_by=owner.id,
        proof_file_id=_clean_optional(proof_file_id),
    )
    db.add(transaction)
    db.flush()
    db.add(
        TransactionItem(
            transaction_code=transaction_code,
            package_id=int(package.id),
            package_name_snapshot=str(package.nama),
            package_price_snapshot=package.harga,
        )
    )
    db.flush()
    return transaction


def _queue_manual_approval(
    db: Session,
    *,
    owner: AdminUser,
    transaction: PaymentTransaction,
    request_id: str,
    operation: str,
    owner_note: str | None,
    claim_code: str | None = None,
) -> TelegramAction:
    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action=f"payment.{operation}.queue",
            resource_type="payment_transaction",
            resource_id=str(transaction.id),
            description=(
                "Manual sale diantrikan melalui Web."
                if operation == "manual_sale"
                else "Manual claim diikat dan diantrikan melalui Web."
            ),
            details={
                "request_id": request_id,
                "transaction_id": transaction.id,
                "transaction_code": transaction.transaction_code,
                "user_id": transaction.user_id,
                "source": transaction.source,
                "promo_used": transaction.promo_used,
                "claim_code": claim_code,
                "owner_note": _clean_optional(owner_note),
                "telegram_api_called": False,
            },
        )
    )
    return queue_transaction_decision(
        db=db,
        owner=owner,
        transaction_id=int(transaction.id),
        decision="approve",
    )


def _replay_transaction(
    db: Session,
    *,
    request_id: str,
    transaction: PaymentTransaction,
    user_id: int,
    package: VipPackage,
    amount: int,
    claim: ManualClaim | None = None,
) -> ManualTransactionResult:
    _assert_transaction_matches(
        transaction,
        user_id=user_id,
        package=package,
        amount=amount,
    )
    action = _load_action(db, int(transaction.id))
    if action is None:
        raise PaymentManualOperationConflictError(
            "Manual operation tersimpan tanpa approval action; recovery owner diperlukan."
        )
    return ManualTransactionResult(
        request_id=request_id,
        replayed=True,
        transaction=transaction,
        action=action,
        claim=claim,
    )


def create_manual_sale(
    *,
    db: Session,
    owner: AdminUser,
    payload: ManualSaleRequest,
) -> ManualTransactionResult:
    transaction_code = _stable_code("MAN-WEB", payload.request_id)
    try:
        _load_user_for_update(db, payload.user_id)
        package = _load_package(db, payload.package_id)
        existing = db.scalar(
            select(PaymentTransaction).where(
                PaymentTransaction.transaction_code == transaction_code
            )
        )
        if existing is not None:
            return _replay_transaction(
                db,
                request_id=payload.request_id,
                transaction=existing,
                user_id=payload.user_id,
                package=package,
                amount=payload.amount,
            )

        active = db.scalar(
            select(PaymentTransaction).where(
                PaymentTransaction.user_id == payload.user_id,
                PaymentTransaction.status.in_(("pending", "processing")),
            )
        )
        if active is not None:
            raise PaymentManualOperationConflictError(
                "User masih memiliki transaksi aktif "
                f"{active.transaction_code or active.id}."
            )

        transaction = _create_transaction(
            db,
            owner=owner,
            user_id=payload.user_id,
            package=package,
            amount=payload.amount,
            transaction_code=transaction_code,
            proof_file_id=payload.proof_file_id,
        )
        action = _queue_manual_approval(
            db,
            owner=owner,
            transaction=transaction,
            request_id=payload.request_id,
            operation="manual_sale",
            owner_note=payload.owner_note,
        )
        return ManualTransactionResult(
            request_id=payload.request_id,
            replayed=False,
            transaction=transaction,
            action=action,
        )
    except (PaymentManualOperationNotFoundError, PaymentManualOperationConflictError):
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(
            select(PaymentTransaction).where(
                PaymentTransaction.transaction_code == transaction_code
            )
        )
        if existing is None:
            raise PaymentManualOperationConflictError(
                "Manual sale bertabrakan dengan transaksi aktif lain."
            ) from exc
        package = _load_package(db, payload.package_id)
        return _replay_transaction(
            db,
            request_id=payload.request_id,
            transaction=existing,
            user_id=payload.user_id,
            package=package,
            amount=payload.amount,
        )
    except Exception:
        db.rollback()
        raise


def create_manual_claim(
    *,
    db: Session,
    owner: AdminUser,
    payload: ManualClaimCreateRequest,
) -> ManualClaimCreateResult:
    claim_code = _stable_code("WCL", payload.request_id, length=20)
    try:
        package = _load_package(db, payload.package_id)
        existing = db.get(ManualClaim, claim_code)
        if existing is not None:
            if (
                existing.package_id != payload.package_id
                or existing.amount != payload.amount
                or existing.customer_note != _clean_optional(payload.customer_note)
            ):
                raise PaymentManualOperationConflictError(
                    "request_id sudah digunakan dengan data manual claim yang berbeda."
                )
            return ManualClaimCreateResult(payload.request_id, True, existing)

        claim = ManualClaim(
            claim_code=claim_code,
            package_id=int(package.id),
            package_name_snapshot=str(package.nama),
            amount=payload.amount,
            owner_id=owner.id,
            customer_note=_clean_optional(payload.customer_note),
            status="pending",
        )
        db.add(claim)
        db.flush()
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="payment.manual_claim.create",
                resource_type="manual_claim",
                resource_id=claim.claim_code,
                description="Manual claim dibuat melalui Web.",
                details={
                    "request_id": payload.request_id,
                    "claim_code": claim.claim_code,
                    "package_id": claim.package_id,
                    "amount": claim.amount,
                    "telegram_api_called": False,
                },
            )
        )
        db.commit()
        db.refresh(claim)
        return ManualClaimCreateResult(payload.request_id, False, claim)
    except (PaymentManualOperationNotFoundError, PaymentManualOperationConflictError):
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        existing = db.get(ManualClaim, claim_code)
        if existing is None:
            raise PaymentManualOperationConflictError(
                "Manual claim gagal dibuat karena konflik data."
            ) from exc
        if (
            existing.package_id != payload.package_id
            or existing.amount != payload.amount
            or existing.customer_note != _clean_optional(payload.customer_note)
        ):
            raise PaymentManualOperationConflictError(
                "request_id sudah digunakan dengan data manual claim yang berbeda."
            ) from exc
        return ManualClaimCreateResult(payload.request_id, True, existing)
    except Exception:
        db.rollback()
        raise


def redeem_manual_claim(
    *,
    db: Session,
    owner: AdminUser,
    claim_code: str,
    payload: ManualClaimRedeemRequest,
) -> ManualTransactionResult:
    normalized_code = claim_code.strip().upper()
    try:
        claim = db.scalar(
            select(ManualClaim)
            .where(ManualClaim.claim_code == normalized_code)
            .with_for_update()
        )
        if claim is None:
            raise PaymentManualOperationNotFoundError("Manual claim tidak ditemukan.")
        if claim.status == "cancelled":
            raise PaymentManualOperationConflictError("Manual claim sudah dibatalkan.")
        if claim.claimed_user_id is not None and claim.claimed_user_id != payload.user_id:
            raise PaymentManualOperationConflictError(
                "Manual claim sudah terikat ke user lain."
            )

        _load_user_for_update(db, payload.user_id)
        package = _load_package(db, claim.package_id)
        transaction_code = claim.transaction_code or _stable_code(
            "MCL-WEB", normalized_code, length=20
        )
        existing = db.scalar(
            select(PaymentTransaction).where(
                PaymentTransaction.transaction_code == transaction_code
            )
        )
        if existing is not None:
            return _replay_transaction(
                db,
                request_id=payload.request_id,
                transaction=existing,
                user_id=payload.user_id,
                package=package,
                amount=claim.amount,
                claim=claim,
            )
        if claim.status not in {"pending", "processing"}:
            raise PaymentManualOperationConflictError(
                f"Manual claim berstatus {claim.status} dan tidak dapat diproses."
            )

        active = db.scalar(
            select(PaymentTransaction).where(
                PaymentTransaction.user_id == payload.user_id,
                PaymentTransaction.status.in_(("pending", "processing")),
            )
        )
        if active is not None:
            raise PaymentManualOperationConflictError(
                "User masih memiliki transaksi aktif "
                f"{active.transaction_code or active.id}."
            )

        claim.claimed_user_id = payload.user_id
        claim.transaction_code = transaction_code
        claim.status = "processing"
        claim.updated_at = datetime.now(timezone.utc)
        transaction = _create_transaction(
            db,
            owner=owner,
            user_id=payload.user_id,
            package=package,
            amount=claim.amount,
            transaction_code=transaction_code,
        )
        action = _queue_manual_approval(
            db,
            owner=owner,
            transaction=transaction,
            request_id=payload.request_id,
            operation="manual_claim",
            owner_note=payload.owner_note,
            claim_code=claim.claim_code,
        )
        return ManualTransactionResult(
            payload.request_id, False, transaction, action, claim
        )
    except (PaymentManualOperationNotFoundError, PaymentManualOperationConflictError):
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise PaymentManualOperationConflictError(
            "Manual claim bertabrakan dengan transaksi aktif lain."
        ) from exc
    except Exception:
        db.rollback()
        raise


def complete_manual_claim_for_transaction(
    db: Session,
    *,
    transaction_code: str | None,
) -> ManualClaim | None:
    code = (transaction_code or "").strip()
    if not code.startswith("MCL-WEB-"):
        return None
    claim = db.scalar(
        select(ManualClaim)
        .where(ManualClaim.transaction_code == code)
        .with_for_update()
    )
    if claim is None or claim.status == "completed":
        return claim
    if claim.status != "processing":
        raise PaymentManualOperationConflictError(
            f"Manual claim berstatus {claim.status} saat transaksi difinalisasi."
        )
    claim.status = "completed"
    claim.updated_at = datetime.now(timezone.utc)
    db.flush()
    return claim
