from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    MemberLink,
    PaymentUser,
    VipEntitlement,
    VipPackage,
)


DEV_USER_ID = 990000001
DEV_USERNAME = "dev_membership_test"
DEV_TRANSACTION_CODE = "DEV-MEMBERSHIP-TEST-0001"
DEV_LINK = "https://t.me/+DEV-MEMBERSHIP-TEST-NOT-REAL"


def verify_dev_database():
    if engine.url.database != "viralinmas_dev":
        raise SystemExit(
            "STOP: script hanya boleh berjalan "
            "di database viralinmas_dev."
        )


def main():
    verify_dev_database()

    now = datetime.now(
        timezone.utc
    )

    with Session(engine) as db:
        package = db.scalar(
            select(VipPackage)
            .where(
                VipPackage.nama.ilike(
                    "DEV Test Package%"
                )
            )
            .order_by(
                VipPackage.id.desc()
            )
        )

        if package is None:
            raise SystemExit(
                "STOP: DEV Test Package tidak ditemukan. "
                "Buat paket test dari Package Management dulu."
            )

        print("=" * 70)
        print(
            "VIRALINMAS MEMBERSHIP REVOKE "
            "DEV TEST SEED"
        )
        print("=" * 70)

        print(
            f"Database   : {engine.url.database}"
        )
        print(
            f"Package ID : {package.id}"
        )
        print(
            f"Package    : {package.nama}"
        )
        print(
            f"User ID    : {DEV_USER_ID}"
        )
        print()

        try:
            user = db.get(
                PaymentUser,
                DEV_USER_ID,
            )

            if user is None:
                user = PaymentUser(
                    user_id=DEV_USER_ID,
                    first_name=(
                        "DEV Membership Test"
                    ),
                    username=DEV_USERNAME,
                    join_date=now,
                    last_active=now,
                )

                db.add(user)

                print(
                    "User       : dibuat"
                )
            else:
                user.first_name = (
                    "DEV Membership Test"
                )
                user.username = (
                    DEV_USERNAME
                )
                user.last_active = now

                print(
                    "User       : sudah ada"
                )

            entitlement = db.scalar(
                select(
                    VipEntitlement
                )
                .where(
                    VipEntitlement.user_id
                    == DEV_USER_ID,
                    VipEntitlement.package_id
                    == package.id,
                )
            )

            if entitlement is None:
                entitlement = VipEntitlement(
                    user_id=DEV_USER_ID,
                    package_id=package.id,
                    source="dev_test",
                    source_ref=(
                        DEV_TRANSACTION_CODE
                    ),
                    status="active",
                    approved_by=None,
                    note=(
                        "Membership dummy untuk "
                        "testing revoke Web DEV"
                    ),
                    created_at=now,
                    updated_at=now,
                )

                db.add(entitlement)

                print(
                    "Entitlement: dibuat active"
                )
            else:
                entitlement.status = (
                    "active"
                )
                entitlement.source = (
                    "dev_test"
                )
                entitlement.source_ref = (
                    DEV_TRANSACTION_CODE
                )
                entitlement.note = (
                    "Membership dummy untuk "
                    "testing revoke Web DEV"
                )
                entitlement.updated_at = (
                    now
                )

                print(
                    "Entitlement: di-reset active"
                )

            member_link = db.scalar(
                select(
                    MemberLink
                )
                .where(
                    MemberLink.user_id
                    == DEV_USER_ID,
                    MemberLink.package_id
                    == package.id,
                )
                .order_by(
                    MemberLink.id.desc()
                )
            )

            if member_link is None:
                member_link = MemberLink(
                    user_id=DEV_USER_ID,
                    username=DEV_USERNAME,
                    link=DEV_LINK,
                    chat_id=package.group_id,
                    group_name=(
                        package.nama
                    ),
                    status="Aktif",
                    promo=None,
                    join_date=now,
                    transaction_code=(
                        DEV_TRANSACTION_CODE
                    ),
                    package_id=package.id,
                )

                db.add(member_link)

                print(
                    "Member Link : dibuat Aktif"
                )
            else:
                member_link.username = (
                    DEV_USERNAME
                )
                member_link.status = (
                    "Aktif"
                )
                member_link.group_name = (
                    package.nama
                )
                member_link.chat_id = (
                    package.group_id
                )
                member_link.transaction_code = (
                    DEV_TRANSACTION_CODE
                )
                member_link.join_date = (
                    now
                )

                print(
                    "Member Link : di-reset Aktif"
                )

            db.commit()

        except Exception:
            db.rollback()
            raise

        print()
        print(
            "SEED SELESAI."
        )
        print(
            "Cari User ID berikut di "
            "Membership Management:"
        )
        print()
        print(
            f"    {DEV_USER_ID}"
        )
        print()


if __name__ == "__main__":
    main()