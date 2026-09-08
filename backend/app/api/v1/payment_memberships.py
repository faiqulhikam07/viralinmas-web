from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from sqlalchemy import (
    distinct,
    func,
    select,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models import (
    AdminUser,
    MemberLink,
    PaymentUser,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    active_entitlement_predicate,
    entitlement_is_active,
    entitlement_is_expired,
)
from app.schemas.common import ApiResponse
from app.schemas.payment_membership import (
    MembershipEntitlementData,
    MembershipLinkData,
    MembershipRestorePreviewData,
    MembershipRevokePreviewData,
    MembershipUserData,
    PaymentMembershipData,
    PaymentMembershipSummaryData,
)


router = APIRouter(
    prefix="/payment/memberships",
    tags=["payment-memberships"],
)


@router.get(
    "/summary",
    response_model=ApiResponse[
        PaymentMembershipSummaryData
    ],
)
def membership_summary(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    active_entitlements = int(
        db.scalar(
            select(func.count())
            .select_from(VipEntitlement)
            .where(
                active_entitlement_predicate()
            )
        )
        or 0
    )

    active_member_links = int(
        db.scalar(
            select(func.count())
            .select_from(MemberLink)
            .where(
                MemberLink.status
                == "Aktif"
            )
        )
        or 0
    )

    entitlement_users = int(
        db.scalar(
            select(
                func.count(
                    distinct(
                        VipEntitlement.user_id
                    )
                )
            )
            .select_from(
                VipEntitlement
            )
        )
        or 0
    )

    orphan_entitlement_users = int(
        db.scalar(
            select(
                func.count(
                    distinct(
                        VipEntitlement.user_id
                    )
                )
            )
            .select_from(
                VipEntitlement
            )
            .outerjoin(
                PaymentUser,
                PaymentUser.user_id
                == VipEntitlement.user_id,
            )
            .where(
                PaymentUser.user_id.is_(
                    None
                )
            )
        )
        or 0
    )

    return ApiResponse(
        data=PaymentMembershipSummaryData(
            active_entitlements=(
                active_entitlements
            ),
            active_member_links=(
                active_member_links
            ),
            entitlement_users=(
                entitlement_users
            ),
            orphan_entitlement_users=(
                orphan_entitlement_users
            ),
            note=(
                "Data membership berasal dari "
                "vip_entitlements dan member_links. "
                "User legacy dapat memiliki "
                "entitlement meskipun row pada "
                "tabel users sudah tidak tersedia."
            ),
        )
    )


@router.get(
    "/{user_id}/packages/{package_id}/revoke-preview",
    response_model=ApiResponse[
        MembershipRevokePreviewData
    ],
)
def revoke_membership_preview(
    user_id: int,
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

    payment_user = db.get(
        PaymentUser,
        user_id,
    )

    all_entitlements = list(
        db.scalars(
            select(
                VipEntitlement
            )
            .where(
                VipEntitlement.user_id
                == user_id,
                VipEntitlement.package_id
                == package_id,
            )
            .order_by(
                VipEntitlement.id.desc()
            )
        ).all()
    )

    all_member_links = list(
        db.scalars(
            select(
                MemberLink
            )
            .where(
                MemberLink.user_id
                == user_id,
                MemberLink.package_id
                == package_id,
            )
            .order_by(
                MemberLink.id.desc()
            )
        ).all()
    )

    if (
        payment_user is None
        and not all_entitlements
        and not all_member_links
    ):
        raise HTTPException(
            status_code=404,
            detail=(
                "Membership user untuk paket "
                "tersebut tidak ditemukan."
            ),
        )

    active_entitlements = [
        item
        for item in all_entitlements
        if entitlement_is_active(item)
    ]

    active_member_links = [
        item
        for item in all_member_links
        if item.status == "Aktif"
    ]

    can_revoke = bool(
        active_entitlements
        or active_member_links
    )

    if can_revoke:
        warning = (
            "Preview saja. Jika revoke nanti "
            "dijalankan, entitlement aktif dan "
            "provisioning aktif untuk kombinasi "
            "user + package ini akan dinonaktifkan. "
            "Histori tidak akan dihapus."
        )
    else:
        warning = (
            "Tidak ada entitlement aktif maupun "
            "member link aktif untuk kombinasi "
            "user + package ini."
        )

    return ApiResponse(
        data=MembershipRevokePreviewData(
            user_id=user_id,
            package_id=package_id,
            package_name=package.nama,
            package_group_id=package.group_id,
            user_exists=(
                payment_user is not None
            ),
            active_entitlement_ids=[
                item.id
                for item
                in active_entitlements
            ],
            active_entitlements_count=len(
                active_entitlements
            ),
            active_member_link_ids=[
                item.id
                for item
                in active_member_links
            ],
            active_member_links_count=len(
                active_member_links
            ),
            can_revoke=can_revoke,
            warning=warning,
        )
    )


@router.get(
    "/{user_id}/packages/{package_id}/restore-preview",
    response_model=ApiResponse[
        MembershipRestorePreviewData
    ],
)
def restore_membership_preview(
    user_id: int,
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

    payment_user = db.get(
        PaymentUser,
        user_id,
    )

    entitlements = list(
        db.scalars(
            select(VipEntitlement)
            .where(
                VipEntitlement.user_id
                == user_id,
                VipEntitlement.package_id
                == package_id,
            )
        ).all()
    )

    member_links = list(
        db.scalars(
            select(MemberLink)
            .where(
                MemberLink.user_id
                == user_id,
                MemberLink.package_id
                == package_id,
            )
        ).all()
    )

    if (
        payment_user is None
        and not entitlements
        and not member_links
    ):
        raise HTTPException(
            status_code=404,
            detail=(
                "Membership user untuk paket "
                "tersebut tidak ditemukan."
            ),
        )

    reference_time = datetime.now(
        timezone.utc
    )

    revoked_entitlements = [
        item
        for item in entitlements
        if (
            item.status == "revoked"
            and not entitlement_is_expired(
                item,
                reference_time=reference_time,
            )
        )
    ]

    expired_entitlements = [
        item
        for item in entitlements
        if entitlement_is_expired(
            item,
            reference_time=reference_time,
        )
    ]

    inactive_member_links = [
        item
        for item in member_links
        if item.status == "Dihapus"
    ]

    active_entitlements = [
        item
        for item in entitlements
        if entitlement_is_active(
            item,
            reference_time=reference_time,
        )
    ]

    active_member_links = [
        item
        for item in member_links
        if item.status == "Aktif"
    ]

    conflict_member_link_ids: list[int] = []

    for candidate in inactive_member_links:
        transaction_code = (
            candidate.transaction_code
            or ""
        ).strip()

        if not transaction_code:
            continue

        conflict = db.scalar(
            select(MemberLink.id)
            .where(
                MemberLink.id
                != candidate.id,
                MemberLink.package_id
                == package_id,
                MemberLink.transaction_code
                == transaction_code,
                MemberLink.status
                == "Aktif",
            )
            .limit(1)
        )

        if conflict is not None:
            conflict_member_link_ids.append(
                int(conflict)
            )

    can_restore = bool(
        revoked_entitlements
        or inactive_member_links
    )

    if active_entitlements:
        can_restore = False

    if active_member_links:
        can_restore = False

    if conflict_member_link_ids:
        can_restore = False

    if expired_entitlements:
        can_restore = False

    if expired_entitlements:
        warning = (
            "Restore diblokir karena entitlement "
            "sudah kedaluwarsa. Lakukan perpanjangan "
            "dengan masa berlaku baru."
        )
    elif can_restore:
        warning = (
            "Restore dapat dijalankan. "
            "Entitlement revoked akan menjadi "
            "active dan member link Dihapus akan "
            "menjadi Aktif. Histori tetap dipertahankan. "
            "Belum ada aksi Telegram."
        )
    elif active_entitlements or active_member_links:
        warning = (
            "Restore diblokir karena kombinasi "
            "user + package ini sudah mempunyai "
            "akses aktif."
        )
    elif conflict_member_link_ids:
        warning = (
            "Restore diblokir karena ditemukan "
            "member link aktif lain dengan "
            "transaction_code + package yang sama."
        )
    else:
        warning = (
            "Tidak ada entitlement revoked atau "
            "member link Dihapus yang dapat direstore."
        )

    return ApiResponse(
        data=MembershipRestorePreviewData(
            user_id=user_id,
            package_id=package_id,
            package_name=package.nama,
            package_group_id=package.group_id,
            user_exists=(
                payment_user is not None
            ),
            revoked_entitlement_ids=[
                item.id
                for item in revoked_entitlements
            ],
            revoked_entitlements_count=len(
                revoked_entitlements
            ),
            expired_entitlement_ids=[
                item.id
                for item in expired_entitlements
            ],
            expired_entitlements_count=len(
                expired_entitlements
            ),
            inactive_member_link_ids=[
                item.id
                for item in inactive_member_links
            ],
            inactive_member_links_count=len(
                inactive_member_links
            ),
            has_active_entitlement=bool(
                active_entitlements
            ),
            has_active_member_link=bool(
                active_member_links
            ),
            conflict_member_link_ids=sorted(
                set(
                    conflict_member_link_ids
                )
            ),
            can_restore=can_restore,
            warning=warning,
        )
    )


@router.get(
    "/{user_id}",
    response_model=ApiResponse[
        PaymentMembershipData
    ],
)
def get_membership(
    user_id: int,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    payment_user = db.get(
        PaymentUser,
        user_id,
    )

    entitlements = list(
        db.scalars(
            select(
                VipEntitlement
            )
            .where(
                VipEntitlement.user_id
                == user_id
            )
            .order_by(
                VipEntitlement.id.desc()
            )
        ).all()
    )

    member_links = list(
        db.scalars(
            select(
                MemberLink
            )
            .where(
                MemberLink.user_id
                == user_id
            )
            .order_by(
                MemberLink.id.desc()
            )
        ).all()
    )

    if (
        payment_user is None
        and not entitlements
        and not member_links
    ):
        raise HTTPException(
            status_code=404,
            detail=(
                "User tidak ditemukan pada "
                "users, vip_entitlements, "
                "maupun member_links."
            ),
        )

    package_ids = {
        item.package_id
        for item in entitlements
        if item.package_id is not None
    }

    package_ids.update(
        item.package_id
        for item in member_links
        if item.package_id is not None
    )

    package_map: dict[
        int,
        VipPackage,
    ] = {}

    if package_ids:
        packages = list(
            db.scalars(
                select(VipPackage)
                .where(
                    VipPackage.id.in_(
                        package_ids
                    )
                )
            ).all()
        )

        package_map = {
            package.id: package
            for package in packages
        }

    reference_time = datetime.now(
        timezone.utc
    )
    entitlement_data = []

    for item in entitlements:
        package = package_map.get(
            item.package_id
        )

        entitlement_data.append(
            MembershipEntitlementData(
                id=item.id,
                package_id=item.package_id,
                package_name=(
                    package.nama
                    if package
                    else None
                ),
                source=item.source,
                source_ref=item.source_ref,
                status=item.status,
                expires_at=item.expires_at,
                is_active=(
                    entitlement_is_active(
                        item,
                        reference_time=(
                            reference_time
                        ),
                    )
                ),
                is_expired=(
                    entitlement_is_expired(
                        item,
                        reference_time=(
                            reference_time
                        ),
                    )
                ),
                approved_by=item.approved_by,
                note=item.note,
                created_at=item.created_at,
                updated_at=item.updated_at,
            )
        )

    member_link_data = []

    for item in member_links:
        package = (
            package_map.get(
                item.package_id
            )
            if item.package_id is not None
            else None
        )

        member_link_data.append(
            MembershipLinkData(
                id=item.id,
                package_id=item.package_id,
                package_name=(
                    package.nama
                    if package
                    else None
                ),
                group_name=item.group_name,
                chat_id=item.chat_id,
                status=item.status,
                promo=item.promo,
                transaction_code=(
                    item.transaction_code
                ),
                join_date=item.join_date,
            )
        )

    entitlements_active = sum(
        1
        for item in entitlements
        if entitlement_is_active(
            item,
            reference_time=reference_time,
        )
    )

    member_links_active = sum(
        1
        for item in member_links
        if item.status == "Aktif"
    )

    return ApiResponse(
        data=PaymentMembershipData(
            user=MembershipUserData(
                user_id=user_id,
                user_exists=(
                    payment_user is not None
                ),
                first_name=(
                    payment_user.first_name
                    if payment_user
                    else None
                ),
                username=(
                    payment_user.username
                    if payment_user
                    else None
                ),
                join_date=(
                    payment_user.join_date
                    if payment_user
                    else None
                ),
                last_active=(
                    payment_user.last_active
                    if payment_user
                    else None
                ),
            ),
            entitlements_total=len(
                entitlements
            ),
            entitlements_active=(
                entitlements_active
            ),
            member_links_total=len(
                member_links
            ),
            member_links_active=(
                member_links_active
            ),
            package_ids=sorted(
                package_ids
            ),
            entitlements=(
                entitlement_data
            ),
            member_links=(
                member_link_data
            ),
        )
    )