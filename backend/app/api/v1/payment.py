from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner
from app.db.session import get_db
from app.models import AdminUser, VipEntitlement
from app.models.vip_entitlement import (
    entitlement_is_active,
    entitlement_is_expired,
)
from app.schemas.common import ApiResponse
from app.schemas.payment import (
    ManualClaimData,
    MemberLinkData,
    PaymentSummary,
    PaymentTransactionData,
    PaymentTransactionDetail,
    PaymentUserData,
    TransactionItemData,
    VipEntitlementData,
    VipPackageData,
)
from app.services.payment_service import (
    get_manual_claim,
    get_package,
    get_transaction,
    get_transaction_items,
    get_user,
    list_entitlements,
    list_manual_claims,
    list_member_links,
    list_packages,
    list_transactions,
    list_users,
    payment_summary,
)


router = APIRouter(
    prefix="/payment",
    tags=["payment"],
)


def transaction_data(row):
    return PaymentTransactionData(
        id=row.id,
        user_id=row.user_id,
        package_type=row.package_type,
        package_label=row.package_label,
        harga_bayar=row.harga_bayar,
        promo_used=row.promo_used,
        status=row.status,
        created_at=row.created_at,
        transaction_code=row.transaction_code,
        source=row.source,
        created_by=row.created_by,
    )


def user_data(row):
    return PaymentUserData(
        user_id=row.user_id,
        first_name=row.first_name,
        username=row.username,
        join_date=row.join_date,
        last_active=row.last_active,
    )


def package_data(row):
    return VipPackageData(
        id=row.id,
        nama=row.nama,
        harga=row.harga,
        duration_days=row.duration_days,
        group_id=row.group_id,
        banner_file_id=row.banner_file_id,
        caption=row.caption,
        is_visible=row.is_visible,
    )


def entitlement_data(
    row: VipEntitlement,
    reference_time: datetime | None = None,
):
    return VipEntitlementData(
        id=row.id,
        user_id=row.user_id,
        package_id=row.package_id,
        source=row.source,
        source_ref=row.source_ref,
        status=row.status,
        approved_by=row.approved_by,
        note=row.note,
        expires_at=row.expires_at,
        is_active=entitlement_is_active(
            row,
            reference_time=reference_time,
        ),
        is_expired=entitlement_is_expired(
            row,
            reference_time=reference_time,
        ),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def member_link_data(row):
    return MemberLinkData(
        id=row.id,
        user_id=row.user_id,
        username=row.username,
        chat_id=row.chat_id,
        group_name=row.group_name,
        status=row.status,
        promo=row.promo,
        join_date=row.join_date,
        transaction_code=row.transaction_code,
        package_id=row.package_id,
    )


def manual_claim_data(row):
    return ManualClaimData(
        claim_code=row.claim_code,
        package_id=row.package_id,
        package_name_snapshot=row.package_name_snapshot,
        amount=row.amount,
        owner_id=row.owner_id,
        customer_note=row.customer_note,
        status=row.status,
        claimed_user_id=row.claimed_user_id,
        transaction_code=row.transaction_code,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get(
    "/summary",
    response_model=ApiResponse[PaymentSummary],
)
def get_payment_summary(
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    return ApiResponse(
        data=payment_summary(db)
    )


@router.get(
    "/transactions",
    response_model=ApiResponse[list[PaymentTransactionData]],
)
def get_transactions(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=500),
    status: str | None = None,
    user_id: int | None = None,
    source: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    rows, total = list_transactions(
        db=db,
        page=page,
        limit=limit,
        status=status,
        user_id=user_id,
        source=source,
        q=q,
    )

    return ApiResponse(
        data=[
            transaction_data(row)
            for row in rows
        ],
        meta={
            "page": page,
            "limit": limit,
            "total": total,
        },
    )


@router.get(
    "/transactions/{transaction_id}",
    response_model=ApiResponse[PaymentTransactionDetail],
)
def get_transaction_detail(
    transaction_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    row = get_transaction(db, transaction_id)

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Transaksi tidak ditemukan.",
        )

    items = []

    if row.transaction_code:
        item_rows = get_transaction_items(
            db,
            row.transaction_code,
        )

        items = [
            TransactionItemData(
                id=item.id,
                transaction_code=item.transaction_code,
                package_id=item.package_id,
                package_name_snapshot=(
                    item.package_name_snapshot
                ),
                package_price_snapshot=(
                    item.package_price_snapshot
                ),
                created_at=item.created_at,
            )
            for item in item_rows
        ]

    return ApiResponse(
        data=PaymentTransactionDetail(
            **transaction_data(row).model_dump(),
            items=items,
        )
    )


@router.get(
    "/users",
    response_model=ApiResponse[list[PaymentUserData]],
)
def get_users(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=500),
    q: str | None = None,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    rows, total = list_users(
        db=db,
        page=page,
        limit=limit,
        q=q,
    )

    return ApiResponse(
        data=[
            user_data(row)
            for row in rows
        ],
        meta={
            "page": page,
            "limit": limit,
            "total": total,
        },
    )


@router.get(
    "/users/{user_id}",
    response_model=ApiResponse[PaymentUserData],
)
def get_user_detail(
    user_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    row = get_user(db, user_id)

    if not row:
        raise HTTPException(
            status_code=404,
            detail="User tidak ditemukan.",
        )

    return ApiResponse(
        data=user_data(row)
    )


@router.get(
    "/packages",
    response_model=ApiResponse[list[VipPackageData]],
)
def get_packages(
    visible: bool | None = None,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    rows = list_packages(
        db=db,
        visible=visible,
    )

    return ApiResponse(
        data=[
            package_data(row)
            for row in rows
        ]
    )


@router.get(
    "/packages/{package_id}",
    response_model=ApiResponse[VipPackageData],
)
def get_package_detail(
    package_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    row = get_package(db, package_id)

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Paket VIP tidak ditemukan.",
        )

    return ApiResponse(
        data=package_data(row)
    )


@router.get(
    "/entitlements",
    response_model=ApiResponse[list[VipEntitlementData]],
)
def get_entitlements(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=500),
    status: str | None = None,
    user_id: int | None = None,
    package_id: int | None = None,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    rows, total = list_entitlements(
        db=db,
        page=page,
        limit=limit,
        status=status,
        user_id=user_id,
        package_id=package_id,
    )
    reference_time = datetime.now(
        timezone.utc
    )

    return ApiResponse(
        data=[
            entitlement_data(
                row,
                reference_time=reference_time,
            )
            for row in rows
        ],
        meta={
            "page": page,
            "limit": limit,
            "total": total,
        },
    )


@router.get(
    "/member-links",
    response_model=ApiResponse[list[MemberLinkData]],
)
def get_member_links(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=500),
    status: str | None = None,
    user_id: int | None = None,
    package_id: int | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    rows, total = list_member_links(
        db=db,
        page=page,
        limit=limit,
        status=status,
        user_id=user_id,
        package_id=package_id,
        q=q,
    )

    return ApiResponse(
        data=[
            member_link_data(row)
            for row in rows
        ],
        meta={
            "page": page,
            "limit": limit,
            "total": total,
        },
    )


@router.get(
    "/manual-claims",
    response_model=ApiResponse[list[ManualClaimData]],
)
def get_manual_claims(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=500),
    status: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    rows, total = list_manual_claims(
        db=db,
        page=page,
        limit=limit,
        status=status,
        q=q,
    )

    return ApiResponse(
        data=[
            manual_claim_data(row)
            for row in rows
        ],
        meta={
            "page": page,
            "limit": limit,
            "total": total,
        },
    )


@router.get(
    "/manual-claims/{claim_code}",
    response_model=ApiResponse[ManualClaimData],
)
def get_manual_claim_detail(
    claim_code: str,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    row = get_manual_claim(
        db,
        claim_code,
    )

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Manual claim tidak ditemukan.",
        )

    return ApiResponse(
        data=manual_claim_data(row)
    )