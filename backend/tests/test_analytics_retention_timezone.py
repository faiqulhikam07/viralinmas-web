"""Analytics retention timezone regression tests.

Reproduces the production-like defect where
GET /api/v1/analytics/overview returned HTTP 500 once the database
contained transactions with user_id: aware timestamptz values from
PostgreSQL could not be compared against naive Python month boundaries.
"""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine, Integer, BigInteger
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    PaymentTransaction,
    VipEntitlement,
    VipPackage,
)
from app.services.analytics_service import AnalyticsService


MODELS = (
    AdminUser,
    AuditLog,
    PaymentTransaction,
    VipEntitlement,
    VipPackage,
)

OWNER_ID = 1201


def _create_test_env():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in MODELS:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    metadata.create_all(engine)

    previous_overrides = app.dependency_overrides.copy()
    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID,
        username="analytics-owner",
        password_hash="fake",
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(owner)
    db.commit()

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app)

    def cleanup():
        db.close()
        app.dependency_overrides = previous_overrides

    return client, db, cleanup


def _seed_transaction(db, user_id, created_at, status="approved"):
    record = PaymentTransaction(
        user_id=user_id,
        package_label="QA Package",
        harga_bayar=50000,
        status=status,
        created_at=created_at,
    )
    db.add(record)
    db.commit()
    return record


def test_retention_handles_aware_transaction_dates():
    client, db, cleanup = _create_test_env()
    try:
        aware_now = datetime.now(timezone.utc)
        _seed_transaction(db, user_id=7001, created_at=aware_now)

        service = AnalyticsService(db)
        retention = service._get_retention_data()

        current_period = aware_now.strftime("%Y-%m")
        periods = {entry.period: entry for entry in retention.data}
        assert current_period in periods
        assert periods[current_period].new_users >= 1
    finally:
        cleanup()


def test_retention_month_boundary_classification_deterministic():
    client, db, cleanup = _create_test_env()
    try:
        now = datetime.now(timezone.utc)
        current_month_start = now.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )
        # Boundary pair around the current-month start: last second of the
        # previous month vs first second of the current month. The "after"
        # timestamp is only valid when it is not in the future.
        before = current_month_start - timedelta(seconds=1)
        after = current_month_start + timedelta(seconds=1)
        _seed_transaction(db, user_id=7102, created_at=before)
        after_expected = after <= now
        if after_expected:
            _seed_transaction(db, user_id=7101, created_at=after)

        service = AnalyticsService(db)
        first = service._get_retention_data()
        second = service._get_retention_data()

        by_period = {entry.period: entry for entry in first.data}
        assert before.strftime("%Y-%m") in by_period
        assert by_period[before.strftime("%Y-%m")].new_users >= 1
        if after_expected:
            assert by_period[after.strftime("%Y-%m")].new_users >= 1
        assert first.data == second.data
    finally:
        cleanup()


def test_retention_empty_dataset_returns_valid_response():
    client, db, cleanup = _create_test_env()
    try:
        service = AnalyticsService(db)
        retention = service._get_retention_data()

        assert retention.data
        for entry in retention.data:
            assert entry.new_users == 0
            assert entry.returning_users == 0
            assert entry.retention_rate == 0
    finally:
        cleanup()


def test_retention_multiple_users_and_months():
    client, db, cleanup = _create_test_env()
    try:
        now = datetime.now(timezone.utc)
        this_month_users = [7201, 7202]
        for user_id in this_month_users:
            _seed_transaction(db, user_id=user_id, created_at=now)
        previous_month = (now.replace(day=1) - timedelta(days=1)).replace(
            hour=12, minute=0, second=0, microsecond=0
        )
        _seed_transaction(db, user_id=7203, created_at=previous_month)
        _seed_transaction(db, user_id=None, created_at=now)

        service = AnalyticsService(db)
        retention = service._get_retention_data()
        by_period = {entry.period: entry for entry in retention.data}

        assert by_period[now.strftime("%Y-%m")].new_users >= 2
        assert by_period[previous_month.strftime("%Y-%m")].new_users >= 1
    finally:
        cleanup()


def test_overview_endpoint_returns_200_with_populated_transactions():
    # NOTE: period=daily because the monthly revenue chart uses the
    # PostgreSQL-only date_trunc function; full-overview-on-PG coverage
    # happens in the disposable-PostgreSQL proof (see CURRENT_TASK).
    client, db, cleanup = _create_test_env()
    try:
        aware_now = datetime.now(timezone.utc)
        _seed_transaction(db, user_id=7301, created_at=aware_now)

        response = client.get("/api/v1/analytics/overview?period=daily")

        assert response.status_code == 200
        payload = response.json()["data"]
        assert payload["summary"]["total_transactions"] >= 1
        assert payload["retention"]["data"]
        assert payload["transaction_status"]["data"]
    finally:
        cleanup()
