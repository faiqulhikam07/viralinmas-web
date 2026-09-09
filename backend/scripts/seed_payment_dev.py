from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    ManualClaim,
    MemberLink,
    PaymentTransaction,
    PaymentUser,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)


now = datetime.now(timezone.utc)


def dt(days: int = 0, hours: int = 0):
    return now - timedelta(days=days, hours=hours)


def main():
    with Session(engine) as db:
        existing = db.scalar(
            select(PaymentUser).where(
                PaymentUser.user_id == 900000001
            )
        )

        if existing:
            print("Payment DEV seed sudah ada. Tidak ada perubahan.")
            return

        users = [
            PaymentUser(
                user_id=900000001,
                first_name="Ahmad",
                username="ahmad_dev",
                join_date=dt(45),
                last_active=dt(hours=1),
            ),
            PaymentUser(
                user_id=900000002,
                first_name="Budi",
                username="budi_test",
                join_date=dt(40),
                last_active=dt(hours=3),
            ),
            PaymentUser(
                user_id=900000003,
                first_name="Citra",
                username="citra_dev",
                join_date=dt(32),
                last_active=dt(days=1),
            ),
            PaymentUser(
                user_id=900000004,
                first_name="Dimas",
                username=None,
                join_date=dt(25),
                last_active=dt(days=2),
            ),
            PaymentUser(
                user_id=900000005,
                first_name="Eka",
                username="eka_test",
                join_date=dt(20),
                last_active=dt(days=3),
            ),
            PaymentUser(
                user_id=900000006,
                first_name="Fajar",
                username="fajar_dev",
                join_date=dt(15),
                last_active=dt(days=4),
            ),
            PaymentUser(
                user_id=900000007,
                first_name="Gita",
                username="gita_test",
                join_date=dt(10),
                last_active=dt(days=5),
            ),
            PaymentUser(
                user_id=900000008,
                first_name="Hadi",
                username=None,
                join_date=dt(5),
                last_active=dt(hours=5),
            ),
        ]

        packages = [
            VipPackage(
                id=101,
                nama="VIP Basic",
                harga=25000,
                group_id=-1009000000101,
                link="https://t.me/+DEV_BASIC",
                banner_file_id=None,
                caption="Paket VIP Basic DEV",
                is_visible=1,
            ),
            VipPackage(
                id=102,
                nama="VIP Pro",
                harga=50000,
                group_id=-1009000000102,
                link="https://t.me/+DEV_PRO",
                banner_file_id=None,
                caption="Paket VIP Pro DEV",
                is_visible=1,
            ),
            VipPackage(
                id=103,
                nama="VIP Premium",
                harga=75000,
                group_id=-1009000000103,
                link="https://t.me/+DEV_PREMIUM",
                banner_file_id=None,
                caption="Paket VIP Premium DEV",
                is_visible=1,
            ),
            VipPackage(
                id=104,
                nama="VIP Bundle",
                harga=100000,
                group_id=-1009000000104,
                link="https://t.me/+DEV_BUNDLE",
                banner_file_id=None,
                caption="Paket VIP Bundle DEV",
                is_visible=1,
            ),
            VipPackage(
                id=105,
                nama="VIP Legacy",
                harga=15000,
                group_id=-1009000000105,
                link="https://t.me/+DEV_LEGACY",
                banner_file_id=None,
                caption="Paket lama untuk testing",
                is_visible=0,
            ),
        ]

        transactions = [
            PaymentTransaction(
                user_id=900000001,
                package_type="single",
                package_label="VIP Basic",
                harga_bayar=25000,
                promo_used=None,
                status="approved",
                created_at=dt(30),
                transaction_code="DEV-TRX-0001",
                source="self_service",
                created_by=None,
                proof_file_id=None,
            ),
            PaymentTransaction(
                user_id=900000002,
                package_type="single",
                package_label="VIP Pro",
                harga_bayar=50000,
                promo_used="HEMAT10",
                status="approved",
                created_at=dt(25),
                transaction_code="DEV-TRX-0002",
                source="self_service",
                created_by=None,
                proof_file_id=None,
            ),
            PaymentTransaction(
                user_id=900000003,
                package_type="take_several",
                package_label="VIP Basic + VIP Pro",
                harga_bayar=70000,
                promo_used=None,
                status="approved",
                created_at=dt(20),
                transaction_code="DEV-TRX-0003",
                source="self_service",
                created_by=None,
                proof_file_id=None,
            ),
            PaymentTransaction(
                user_id=900000004,
                package_type="single",
                package_label="VIP Premium",
                harga_bayar=75000,
                promo_used=None,
                status="approved",
                created_at=dt(15),
                transaction_code="DEV-TRX-0004",
                source="manual_owner",
                created_by=1,
                proof_file_id="DEV_PROOF_FILE",
            ),
            PaymentTransaction(
                user_id=900000005,
                package_type="take_all",
                package_label="VIP Bundle",
                harga_bayar=100000,
                promo_used="BUNDLE",
                status="approved",
                created_at=dt(10),
                transaction_code="DEV-TRX-0005",
                source="self_service",
                created_by=None,
                proof_file_id=None,
            ),
            PaymentTransaction(
                user_id=900000006,
                package_type="single",
                package_label="VIP Pro",
                harga_bayar=50000,
                promo_used=None,
                status="pending",
                created_at=dt(hours=5),
                transaction_code="DEV-TRX-0006",
                source="self_service",
                created_by=None,
                proof_file_id=None,
            ),
            PaymentTransaction(
                user_id=900000007,
                package_type="single",
                package_label="VIP Premium",
                harga_bayar=75000,
                promo_used=None,
                status="processing",
                created_at=dt(hours=3),
                transaction_code="DEV-TRX-0007",
                source="manual_owner",
                created_by=1,
                proof_file_id="DEV_PROCESSING_PROOF",
            ),
            PaymentTransaction(
                user_id=900000008,
                package_type="single",
                package_label="VIP Basic",
                harga_bayar=25000,
                promo_used=None,
                status="cancelled",
                created_at=dt(days=2),
                transaction_code="DEV-TRX-0008",
                source="self_service",
                created_by=None,
                proof_file_id=None,
            ),
        ]

        items = [
            TransactionItem(
                transaction_code="DEV-TRX-0001",
                package_id=101,
                package_name_snapshot="VIP Basic",
                package_price_snapshot=25000,
                created_at=dt(30),
            ),
            TransactionItem(
                transaction_code="DEV-TRX-0002",
                package_id=102,
                package_name_snapshot="VIP Pro",
                package_price_snapshot=50000,
                created_at=dt(25),
            ),
            TransactionItem(
                transaction_code="DEV-TRX-0003",
                package_id=101,
                package_name_snapshot="VIP Basic",
                package_price_snapshot=25000,
                created_at=dt(20),
            ),
            TransactionItem(
                transaction_code="DEV-TRX-0003",
                package_id=102,
                package_name_snapshot="VIP Pro",
                package_price_snapshot=50000,
                created_at=dt(20),
            ),
            TransactionItem(
                transaction_code="DEV-TRX-0004",
                package_id=103,
                package_name_snapshot="VIP Premium",
                package_price_snapshot=75000,
                created_at=dt(15),
            ),
            TransactionItem(
                transaction_code="DEV-TRX-0005",
                package_id=104,
                package_name_snapshot="VIP Bundle",
                package_price_snapshot=100000,
                created_at=dt(10),
            ),
            TransactionItem(
                transaction_code="DEV-TRX-0006",
                package_id=102,
                package_name_snapshot="VIP Pro",
                package_price_snapshot=50000,
                created_at=dt(hours=5),
            ),
            TransactionItem(
                transaction_code="DEV-TRX-0007",
                package_id=103,
                package_name_snapshot="VIP Premium",
                package_price_snapshot=75000,
                created_at=dt(hours=3),
            ),
        ]

        entitlements = [
            VipEntitlement(
                user_id=900000001,
                package_id=101,
                source="transaction",
                source_ref="DEV-TRX-0001",
                status="active",
                approved_by=None,
                note="DEV seed",
                created_at=dt(30),
                updated_at=dt(30),
            ),
            VipEntitlement(
                user_id=900000002,
                package_id=102,
                source="transaction",
                source_ref="DEV-TRX-0002",
                status="active",
                approved_by=None,
                note="DEV seed",
                created_at=dt(25),
                updated_at=dt(25),
            ),
            VipEntitlement(
                user_id=900000003,
                package_id=101,
                source="transaction",
                source_ref="DEV-TRX-0003",
                status="active",
                approved_by=None,
                note="DEV seed",
                created_at=dt(20),
                updated_at=dt(20),
            ),
            VipEntitlement(
                user_id=900000003,
                package_id=102,
                source="transaction",
                source_ref="DEV-TRX-0003",
                status="active",
                approved_by=None,
                note="DEV seed",
                created_at=dt(20),
                updated_at=dt(20),
            ),
            VipEntitlement(
                user_id=900000004,
                package_id=103,
                source="manual_owner",
                source_ref="DEV-TRX-0004",
                status="active",
                approved_by=1,
                note="Manual owner DEV",
                created_at=dt(15),
                updated_at=dt(15),
            ),
            VipEntitlement(
                user_id=900000005,
                package_id=104,
                source="transaction",
                source_ref="DEV-TRX-0005",
                status="active",
                approved_by=None,
                note="DEV seed",
                created_at=dt(10),
                updated_at=dt(10),
            ),
        ]

        links = [
            MemberLink(
                user_id=900000001,
                username="ahmad_dev",
                link="https://t.me/+DEV_MEMBER_0001",
                chat_id=-1009000000101,
                group_name="VIP Basic",
                status="Aktif",
                promo=None,
                join_date=dt(30),
                transaction_code="DEV-TRX-0001",
                package_id=101,
            ),
            MemberLink(
                user_id=900000002,
                username="budi_test",
                link="https://t.me/+DEV_MEMBER_0002",
                chat_id=-1009000000102,
                group_name="VIP Pro",
                status="Aktif",
                promo="HEMAT10",
                join_date=dt(25),
                transaction_code="DEV-TRX-0002",
                package_id=102,
            ),
            MemberLink(
                user_id=900000003,
                username="citra_dev",
                link="https://t.me/+DEV_MEMBER_0003A",
                chat_id=-1009000000101,
                group_name="VIP Basic",
                status="Aktif",
                promo=None,
                join_date=dt(20),
                transaction_code="DEV-TRX-0003",
                package_id=101,
            ),
            MemberLink(
                user_id=900000003,
                username="citra_dev",
                link="https://t.me/+DEV_MEMBER_0003B",
                chat_id=-1009000000102,
                group_name="VIP Pro",
                status="Aktif",
                promo=None,
                join_date=dt(20),
                transaction_code="DEV-TRX-0003",
                package_id=102,
            ),
            MemberLink(
                user_id=900000004,
                username=None,
                link="https://t.me/+DEV_MEMBER_0004",
                chat_id=-1009000000103,
                group_name="VIP Premium",
                status="Aktif",
                promo=None,
                join_date=dt(15),
                transaction_code="DEV-TRX-0004",
                package_id=103,
            ),
            MemberLink(
                user_id=900000005,
                username="eka_test",
                link="https://t.me/+DEV_MEMBER_0005",
                chat_id=-1009000000104,
                group_name="VIP Bundle",
                status="Aktif",
                promo="BUNDLE",
                join_date=dt(10),
                transaction_code="DEV-TRX-0005",
                package_id=104,
            ),
        ]

        claims = [
            ManualClaim(
                claim_code="DEV-CLAIM-001",
                package_id=102,
                package_name_snapshot="VIP Pro",
                amount=50000,
                owner_id=1,
                customer_note="Test manual sale pending",
                status="pending",
                claimed_user_id=None,
                transaction_code=None,
                created_at=dt(hours=2),
                updated_at=dt(hours=2),
            ),
            ManualClaim(
                claim_code="DEV-CLAIM-002",
                package_id=103,
                package_name_snapshot="VIP Premium",
                amount=75000,
                owner_id=1,
                customer_note="Test completed claim",
                status="completed",
                claimed_user_id=900000004,
                transaction_code="DEV-TRX-0004",
                created_at=dt(days=15, hours=2),
                updated_at=dt(days=15),
            ),
        ]

        db.add_all(users)
        db.add_all(packages)
        db.add_all(transactions)
        db.add_all(items)
        db.add_all(entitlements)
        db.add_all(links)
        db.add_all(claims)

        db.commit()

        print("Payment DEV seed berhasil.")
        print(f"Users: {len(users)}")
        print(f"Packages: {len(packages)}")
        print(f"Transactions: {len(transactions)}")
        print(f"Transaction Items: {len(items)}")
        print(f"Entitlements: {len(entitlements)}")
        print(f"Member Links: {len(links)}")
        print(f"Manual Claims: {len(claims)}")


if __name__ == "__main__":
    main()