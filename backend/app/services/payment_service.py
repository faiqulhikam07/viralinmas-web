from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    ManualClaim,
    MemberLink,
    PaymentTransaction,
    PaymentUser,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    active_entitlement_predicate,
)
from app.schemas.payment import PaymentSummary


def payment_summary(db: Session) -> PaymentSummary:
    users_total = db.scalar(
        select(func.count()).select_from(PaymentUser)
    ) or 0

    transactions_total = db.scalar(
        select(func.count()).select_from(PaymentTransaction)
    ) or 0

    transactions_pending = db.scalar(
        select(func.count())
        .select_from(PaymentTransaction)
        .where(PaymentTransaction.status == "pending")
    ) or 0

    transactions_processing = db.scalar(
        select(func.count())
        .select_from(PaymentTransaction)
        .where(PaymentTransaction.status == "processing")
    ) or 0

    transactions_approved = db.scalar(
        select(func.count())
        .select_from(PaymentTransaction)
        .where(PaymentTransaction.status == "approved")
    ) or 0

    revenue_approved = db.scalar(
        select(
            func.coalesce(
                func.sum(PaymentTransaction.harga_bayar),
                0,
            )
        ).where(PaymentTransaction.status == "approved")
    ) or 0

    packages_total = db.scalar(
        select(func.count()).select_from(VipPackage)
    ) or 0

    packages_visible = db.scalar(
        select(func.count())
        .select_from(VipPackage)
        .where(VipPackage.is_visible == 1)
    ) or 0

    entitlements_active = db.scalar(
        select(func.count())
        .select_from(VipEntitlement)
        .where(active_entitlement_predicate())
    ) or 0

    member_links_active = db.scalar(
        select(func.count())
        .select_from(MemberLink)
        .where(MemberLink.status == "Aktif")
    ) or 0

    manual_claims_pending = db.scalar(
        select(func.count())
        .select_from(ManualClaim)
        .where(ManualClaim.status == "pending")
    ) or 0

    return PaymentSummary(
        users_total=users_total,
        transactions_total=transactions_total,
        transactions_pending=transactions_pending,
        transactions_processing=transactions_processing,
        transactions_approved=transactions_approved,
        revenue_approved=revenue_approved,
        packages_total=packages_total,
        packages_visible=packages_visible,
        entitlements_active=entitlements_active,
        member_links_active=member_links_active,
        manual_claims_pending=manual_claims_pending,
    )


def list_transactions(
    db: Session,
    page: int = 1,
    limit: int = 50,
    status: str | None = None,
    user_id: int | None = None,
    source: str | None = None,
    q: str | None = None,
):
    filters = []

    if status:
        filters.append(PaymentTransaction.status == status)

    if user_id is not None:
        filters.append(PaymentTransaction.user_id == user_id)

    if source:
        filters.append(PaymentTransaction.source == source)

    if q and q.strip():
        pattern = f"%{q.strip()}%"

        filters.append(
            or_(
                PaymentTransaction.transaction_code.ilike(pattern),
                PaymentTransaction.package_label.ilike(pattern),
                PaymentTransaction.promo_used.ilike(pattern),
            )
        )

    total = db.scalar(
        select(func.count())
        .select_from(PaymentTransaction)
        .where(*filters)
    ) or 0

    rows = db.scalars(
        select(PaymentTransaction)
        .where(*filters)
        .order_by(
            PaymentTransaction.created_at.desc().nullslast(),
            PaymentTransaction.id.desc(),
        )
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return rows, total


def get_transaction(
    db: Session,
    transaction_id: int,
):
    return db.get(PaymentTransaction, transaction_id)


def get_transaction_items(
    db: Session,
    transaction_code: str,
):
    return db.scalars(
        select(TransactionItem)
        .where(
            TransactionItem.transaction_code
            == transaction_code
        )
        .order_by(TransactionItem.id)
    ).all()


def list_users(
    db: Session,
    page: int = 1,
    limit: int = 50,
    q: str | None = None,
):
    filters = []

    if q and q.strip():
        pattern = f"%{q.strip()}%"

        filters.append(
            or_(
                PaymentUser.first_name.ilike(pattern),
                PaymentUser.username.ilike(pattern),
            )
        )

    total = db.scalar(
        select(func.count())
        .select_from(PaymentUser)
        .where(*filters)
    ) or 0

    rows = db.scalars(
        select(PaymentUser)
        .where(*filters)
        .order_by(
            PaymentUser.last_active.desc().nullslast(),
            PaymentUser.user_id.desc(),
        )
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return rows, total


def get_user(
    db: Session,
    user_id: int,
):
    return db.get(PaymentUser, user_id)


def list_packages(
    db: Session,
    visible: bool | None = None,
):
    filters = []

    if visible is not None:
        filters.append(
            VipPackage.is_visible == (1 if visible else 0)
        )

    return db.scalars(
        select(VipPackage)
        .where(*filters)
        .order_by(VipPackage.id)
    ).all()


def get_package(
    db: Session,
    package_id: int,
):
    return db.get(VipPackage, package_id)


def list_entitlements(
    db: Session,
    page: int = 1,
    limit: int = 50,
    status: str | None = None,
    user_id: int | None = None,
    package_id: int | None = None,
):
    filters = []

    if status == "active":
        filters.append(
            active_entitlement_predicate()
        )
    elif status:
        filters.append(VipEntitlement.status == status)

    if user_id is not None:
        filters.append(VipEntitlement.user_id == user_id)

    if package_id is not None:
        filters.append(
            VipEntitlement.package_id == package_id
        )

    total = db.scalar(
        select(func.count())
        .select_from(VipEntitlement)
        .where(*filters)
    ) or 0

    rows = db.scalars(
        select(VipEntitlement)
        .where(*filters)
        .order_by(VipEntitlement.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return rows, total


def list_member_links(
    db: Session,
    page: int = 1,
    limit: int = 50,
    status: str | None = None,
    user_id: int | None = None,
    package_id: int | None = None,
    q: str | None = None,
):
    filters = []

    if status:
        filters.append(MemberLink.status == status)

    if user_id is not None:
        filters.append(MemberLink.user_id == user_id)

    if package_id is not None:
        filters.append(MemberLink.package_id == package_id)

    if q and q.strip():
        pattern = f"%{q.strip()}%"

        filters.append(
            or_(
                MemberLink.username.ilike(pattern),
                MemberLink.group_name.ilike(pattern),
                MemberLink.transaction_code.ilike(pattern),
            )
        )

    total = db.scalar(
        select(func.count())
        .select_from(MemberLink)
        .where(*filters)
    ) or 0

    rows = db.scalars(
        select(MemberLink)
        .where(*filters)
        .order_by(MemberLink.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return rows, total


def list_manual_claims(
    db: Session,
    page: int = 1,
    limit: int = 50,
    status: str | None = None,
    q: str | None = None,
):
    filters = []

    if status:
        filters.append(ManualClaim.status == status)

    if q and q.strip():
        pattern = f"%{q.strip()}%"

        filters.append(
            or_(
                ManualClaim.claim_code.ilike(pattern),
                ManualClaim.package_name_snapshot.ilike(pattern),
                ManualClaim.transaction_code.ilike(pattern),
            )
        )

    total = db.scalar(
        select(func.count())
        .select_from(ManualClaim)
        .where(*filters)
    ) or 0

    rows = db.scalars(
        select(ManualClaim)
        .where(*filters)
        .order_by(
            ManualClaim.created_at.desc().nullslast()
        )
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return rows, total


def get_manual_claim(
    db: Session,
    claim_code: str,
):
    return db.get(ManualClaim, claim_code)