"""B05 PostgreSQL idempotency and row-lock verification."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url


if os.getenv("B05_POSTGRES_TEST") != "1":
    pytest.skip(
        "B05 PostgreSQL tests require B05_POSTGRES_TEST=1",
        allow_module_level=True,
    )

url = make_url(os.getenv("DATABASE_URL", ""))
expected_port = int(os.getenv("B05_POSTGRES_TEST_PORT", "55435"))
errors: list[str] = []
if os.getenv("APP_ENV") != "test":
    errors.append("APP_ENV must be exactly test")
if url.drivername != "postgresql+psycopg":
    errors.append("DATABASE_URL must use postgresql+psycopg")
if (url.host, url.port, url.database) != (
    "127.0.0.1",
    expected_port,
    "viralinmas_b05_test",
):
    errors.append(
        "DATABASE_URL identity must be "
        f"127.0.0.1:{expected_port}/viralinmas_b05_test"
    )
if errors:
    raise RuntimeError("Unsafe B05 PostgreSQL test environment: " + "; ".join(errors))


from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    AuditLog,
    ManualClaim,
    PaymentTransaction,
    PaymentUser,
    TelegramAction,
    TransactionItem,
    VipPackage,
)
from app.schemas.payment_manual_operations import (  # noqa: E402
    ManualClaimCreateRequest,
    ManualClaimRedeemRequest,
    ManualSaleRequest,
)
from app.services.payment_manual_operations_service import (  # noqa: E402
    create_manual_claim,
    create_manual_sale,
    redeem_manual_claim,
)


OWNER_ID = 9905
PACKAGE_ID = 99051
SALE_USER_ID = 990501
CLAIM_USER_ID = 990502


def _cleanup(db):
    transaction_codes = list(
        db.scalars(
            select(PaymentTransaction.transaction_code).where(
                PaymentTransaction.user_id.in_((SALE_USER_ID, CLAIM_USER_ID))
            )
        ).all()
    )
    db.execute(delete(AuditLog).where(AuditLog.admin_user_id == OWNER_ID))
    db.execute(
        delete(TelegramAction).where(
            TelegramAction.user_id.in_((SALE_USER_ID, CLAIM_USER_ID))
        )
    )
    if transaction_codes:
        db.execute(
            delete(TransactionItem).where(
                TransactionItem.transaction_code.in_(transaction_codes)
            )
        )
    db.execute(
        delete(PaymentTransaction).where(
            PaymentTransaction.user_id.in_((SALE_USER_ID, CLAIM_USER_ID))
        )
    )
    db.execute(delete(ManualClaim).where(ManualClaim.owner_id == OWNER_ID))
    db.execute(delete(PaymentUser).where(PaymentUser.user_id.in_((SALE_USER_ID, CLAIM_USER_ID))))
    db.execute(delete(VipPackage).where(VipPackage.id == PACKAGE_ID))
    db.execute(delete(AdminUser).where(AdminUser.id == OWNER_ID))
    db.commit()


@pytest.fixture
def seeded():
    db = SessionLocal()
    _cleanup(db)
    db.add_all(
        [
            AdminUser(
                id=OWNER_ID,
                username="b05-pg-owner",
                password_hash="local-test-only",
                role=AdminRole.OWNER,
                is_active=True,
            ),
            PaymentUser(user_id=SALE_USER_ID, first_name="B05 Sale"),
            PaymentUser(user_id=CLAIM_USER_ID, first_name="B05 Claim"),
            VipPackage(
                id=PACKAGE_ID,
                nama="B05 PostgreSQL Package",
                harga=1000,
                duration_days=30,
                link="https://t.me/+b05-local-only",
                is_visible=1,
            ),
        ]
    )
    db.commit()
    db.close()
    try:
        yield
    finally:
        cleanup = SessionLocal()
        try:
            _cleanup(cleanup)
        finally:
            cleanup.close()


def test_postgres_concurrent_manual_sale_replay_creates_exactly_one(seeded):
    barrier = Barrier(2)

    def execute():
        db = SessionLocal()
        try:
            owner = db.get(AdminUser, OWNER_ID)
            barrier.wait()
            return create_manual_sale(
                db=db,
                owner=owner,
                payload=ManualSaleRequest(
                    request_id="b05-pg-sale-concurrent",
                    user_id=SALE_USER_ID,
                    package_id=PACKAGE_ID,
                    amount=1000,
                ),
            ).replayed
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(execute) for _ in range(2)]
        replayed = sorted(future.result() for future in futures)

    assert replayed == [False, True]
    db = SessionLocal()
    try:
        transaction = db.scalars(
            select(PaymentTransaction).where(PaymentTransaction.user_id == SALE_USER_ID)
        ).one()
        assert transaction.source == "manual_owner"
        assert transaction.promo_used is None
        assert db.scalar(
            select(func.count()).select_from(TransactionItem).where(
                TransactionItem.transaction_code == transaction.transaction_code
            )
        ) == 1
        assert db.scalar(
            select(func.count()).select_from(TelegramAction).where(
                TelegramAction.user_id == SALE_USER_ID
            )
        ) == 1
    finally:
        db.close()


def test_postgres_concurrent_manual_claim_redeem_creates_exactly_one(seeded):
    setup = SessionLocal()
    try:
        owner = setup.get(AdminUser, OWNER_ID)
        claim = create_manual_claim(
            db=setup,
            owner=owner,
            payload=ManualClaimCreateRequest(
                request_id="b05-pg-claim-create",
                package_id=PACKAGE_ID,
                amount=1000,
            ),
        ).claim
        claim_code = claim.claim_code
    finally:
        setup.close()

    barrier = Barrier(2)

    def execute():
        db = SessionLocal()
        try:
            owner = db.get(AdminUser, OWNER_ID)
            barrier.wait()
            return redeem_manual_claim(
                db=db,
                owner=owner,
                claim_code=claim_code,
                payload=ManualClaimRedeemRequest(
                    request_id="b05-pg-claim-redeem",
                    user_id=CLAIM_USER_ID,
                ),
            ).replayed
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(execute) for _ in range(2)]
        replayed = sorted(future.result() for future in futures)

    assert replayed == [False, True]
    db = SessionLocal()
    try:
        claim = db.get(ManualClaim, claim_code)
        assert claim.status == "processing"
        assert claim.claimed_user_id == CLAIM_USER_ID
        transaction = db.scalars(
            select(PaymentTransaction).where(PaymentTransaction.user_id == CLAIM_USER_ID)
        ).one()
        assert claim.transaction_code == transaction.transaction_code
        assert db.scalar(
            select(func.count()).select_from(TransactionItem).where(
                TransactionItem.transaction_code == transaction.transaction_code
            )
        ) == 1
        assert db.scalar(
            select(func.count()).select_from(TelegramAction).where(
                TelegramAction.user_id == CLAIM_USER_ID
            )
        ) == 1
    finally:
        db.close()
