from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import (
    require_fresh_owner_password,
    service_payload,
)
from app.db.session import get_db
from app.models import (
    AdminUser,
    MemberLink,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    active_entitlement_predicate,
)
from app.schemas.common import ApiResponse
from app.schemas.payment_package_write import (
    VipPackageCreate,
    VipPackageDeleteData,
    VipPackageDeleteRequest,
    VipPackageDeleteRequestPayload,
    VipPackageLifecycleData,
    VipPackageLifecycleUpdate,
    VipPackageLifecycleUpdateRequest,
    VipPackageManageData,
    VipPackageUpdate,
    VipPackageUpdateRequest,
    VipPackageUsageData,
)
from app.services.payment_package_write_service import (
    PackageHardDeleteDisabledError,
    PackageLifecycleConflictError,
    PackageNotFoundError,
    create_package,
    delete_package,
    load_package_for_update,
    package_is_retired,
    set_package_retired,
    update_package,
)


router = APIRouter(
    prefix="/payment/packages",
    tags=["payment-package-management"],
)


def manage_data(
    package: VipPackage,
) -> VipPackageManageData:
    return VipPackageManageData(
        id=package.id,
        nama=package.nama,
        harga=package.harga,
        duration_days=package.duration_days,
        group_id=package.group_id,
        link=package.link,
        banner_file_id=package.banner_file_id,
        caption=package.caption,
        is_visible=package.is_visible,
    )


@router.get(
    "/{package_id}/manage",
    response_model=ApiResponse[
        VipPackageManageData
    ],
)
def get_package_management(
    package_id: int,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    package = db.get(
        VipPackage,
        package_id,
    )

    if not package:
        raise HTTPException(
            status_code=404,
            detail="Paket VIP tidak ditemukan.",
        )

    return ApiResponse(
        data=manage_data(package)
    )


@router.get(
    "/{package_id}/usage",
    response_model=ApiResponse[
        VipPackageUsageData
    ],
)
def get_package_usage(
    package_id: int,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    package = db.get(
        VipPackage,
        package_id,
    )

    if not package:
        raise HTTPException(
            status_code=404,
            detail="Paket VIP tidak ditemukan.",
        )

    entitlements_total = int(
        db.scalar(
            select(func.count())
            .select_from(VipEntitlement)
            .where(
                VipEntitlement.package_id
                == package_id
            )
        )
        or 0
    )

    entitlements_active = int(
        db.scalar(
            select(func.count())
            .select_from(VipEntitlement)
            .where(
                VipEntitlement.package_id
                == package_id,
                active_entitlement_predicate(),
            )
        )
        or 0
    )

    member_links_total = int(
        db.scalar(
            select(func.count())
            .select_from(MemberLink)
            .where(
                MemberLink.package_id
                == package_id
            )
        )
        or 0
    )

    member_links_active = int(
        db.scalar(
            select(func.count())
            .select_from(MemberLink)
            .where(
                MemberLink.package_id
                == package_id,
                MemberLink.status
                == "Aktif",
            )
        )
        or 0
    )

    transaction_items_total = int(
        db.scalar(
            select(func.count())
            .select_from(TransactionItem)
            .where(
                TransactionItem.package_id
                == package_id
            )
        )
        or 0
    )

    has_dependencies = any(
        [
            entitlements_total > 0,
            member_links_total > 0,
            transaction_items_total > 0,
        ]
    )

    return ApiResponse(
        data=VipPackageUsageData(
            package_id=package_id,
            entitlements_total=(
                entitlements_total
            ),
            entitlements_active=(
                entitlements_active
            ),
            member_links_total=(
                member_links_total
            ),
            member_links_active=(
                member_links_active
            ),
            transaction_items_total=(
                transaction_items_total
            ),
            has_dependencies=(
                has_dependencies
            ),
            legacy_transaction_note=(
                "Transaksi legacy Payment v11 "
                "tidak selalu memiliki package_id. "
                "transaction_items pada snapshot "
                "production dapat kosong, sehingga "
                "jumlah transaksi lama yang terkait "
                "paket ini tidak dapat dipastikan "
                "hanya dari relasi package_id."
            ),
        )
    )


@router.post(
    "",
    response_model=ApiResponse[
        VipPackageManageData
    ],
    status_code=status.HTTP_201_CREATED,
)
def create_vip_package(
    payload: VipPackageCreate,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    package = create_package(
        db=db,
        owner=owner,
        payload=payload,
    )

    return ApiResponse(
        data=manage_data(package)
    )


@router.patch(
    "/{package_id}",
    response_model=ApiResponse[
        VipPackageManageData
    ],
)
def update_vip_package(
    package_id: int,
    payload: VipPackageUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    package = db.get(
        VipPackage,
        package_id,
    )

    if not package:
        raise HTTPException(
            status_code=404,
            detail="Paket VIP tidak ditemukan.",
        )

    package = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=service_payload(
            payload,
            VipPackageUpdate,
        ),
    )

    return ApiResponse(
        data=manage_data(package)
    )


@router.post(
    "/{package_id}/lifecycle",
    response_model=ApiResponse[
        VipPackageLifecycleData
    ],
)
def change_package_lifecycle(
    package_id: int,
    payload: VipPackageLifecycleUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        package = load_package_for_update(
            db, package_id
        )
    except PackageNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Paket VIP tidak ditemukan.",
        )

    try:
        package, changed = set_package_retired(
            db=db,
            owner=owner,
            package=package,
            payload=service_payload(
                payload,
                VipPackageLifecycleUpdate,
            ),
        )
    except PackageLifecycleConflictError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    return ApiResponse(
        data=VipPackageLifecycleData(
            id=package.id,
            retired=package_is_retired(package),
            is_visible=package.is_visible,
            changed=changed,
        ),
        meta={"changed": changed},
    )


@router.delete(
    "/{package_id}",
    response_model=ApiResponse[
        VipPackageDeleteData
    ],
)
def remove_vip_package(
    package_id: int,
    payload: VipPackageDeleteRequestPayload,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        package = load_package_for_update(
            db, package_id
        )
    except PackageNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Paket VIP tidak ditemukan.",
        )

    try:
        deleted_id = delete_package(
            db=db,
            owner=owner,
            package=package,
            payload=service_payload(
                payload,
                VipPackageDeleteRequest,
            ),
        )
    except PackageHardDeleteDisabledError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )
    except PackageLifecycleConflictError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    return ApiResponse(
        data=VipPackageDeleteData(
            deleted=True,
            id=deleted_id,
        )
    )