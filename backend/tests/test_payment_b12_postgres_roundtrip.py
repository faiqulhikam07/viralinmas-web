import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

if os.getenv("B12_POSTGRES_TEST") != "1":
    pytest.skip(
        "B12 PostgreSQL tests require B12_POSTGRES_TEST=1",
        allow_module_level=True,
    )

_guard_errors: list[str] = []

if os.getenv("APP_ENV") != "test":
    _guard_errors.append("APP_ENV must be exactly 'test'.")

if os.getenv("PAYMENT_IMPORT_ALLOW_PRODUCTION", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}:
    _guard_errors.append("PAYMENT_IMPORT_ALLOW_PRODUCTION must be false.")

_database_url = os.getenv("DATABASE_URL", "")

try:
    _url = make_url(_database_url)
except Exception as exc:
    raise RuntimeError(
        "B12 safety guard rejected invalid DATABASE_URL."
    ) from exc

if _url.drivername != "postgresql+psycopg":
    _guard_errors.append("DATABASE_URL driver must be postgresql+psycopg.")

if _url.host != "127.0.0.1":
    _guard_errors.append("DATABASE_URL host must be 127.0.0.1.")

if _url.port != 55442:
    _guard_errors.append("DATABASE_URL port must be exactly 55442.")

if _url.database != "viralinmas_b12_test":
    _guard_errors.append(
        "DATABASE_URL database must be viralinmas_b12_test."
    )

if _url.username != "viralinmas_b12":
    _guard_errors.append("DATABASE_URL username must be viralinmas_b12.")

if _guard_errors:
    raise RuntimeError(
        "Unsafe B12 PostgreSQL test environment:\n- "
        + "\n- ".join(_guard_errors)
    )

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.db.session import SessionLocal, engine
from app.models import (
    ManualClaim,
    MemberLink,
    PaymentTransaction,
    PaymentUser,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from scripts import import_payment_sqlite as importer

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _migration_head() -> str:
    """Resolve the expected Alembic head from the migration scripts.

    The rehearsal always upgrades to ``head``. Deriving the expected revision
    from the migration metadata (instead of hardcoding it) keeps this guard
    correct as later milestones append revisions to the chain.
    """
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    head = ScriptDirectory.from_config(cfg).get_heads()[0]
    assert head, "Alembic migration metadata exposes no head revision."
    return head


HEAD_REVISION = _migration_head()

NAIVE_TZ = "Asia/Jakarta"

EXPECTED_COUNTS = {
    "users": 4,
    "vip_packages": 2,
    "transactions": 3,
    "transaction_items": 3,
    "member_links": 3,
    "manual_claims": 1,
    "vip_entitlements": 4,
}


def _alembic_config() -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", _database_url)
    return cfg


def _current_heads() -> list[str]:
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        return list(context.get_current_heads())


def _table_names() -> set[str]:
    return set(inspect(engine).get_table_names())


def _create_synthetic_sqlite(path: str, *, duplicate_code: bool = False) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.executescript(
            """
            CREATE TABLE users (
                user_id INTEGER PRIMARY KEY,
                first_name TEXT,
                username TEXT,
                join_date TEXT,
                last_active TEXT
            );
            CREATE TABLE vip_packages (
                id INTEGER PRIMARY KEY,
                nama TEXT,
                harga INTEGER,
                duration_days INTEGER,
                group_id INTEGER,
                link TEXT,
                is_visible INTEGER
            );
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY,
                user_id INTEGER,
                package_type TEXT,
                package_label TEXT,
                harga_bayar INTEGER,
                status TEXT,
                created_at TEXT,
                transaction_code TEXT,
                source TEXT
            );
            CREATE TABLE transaction_items (
                id INTEGER PRIMARY KEY,
                transaction_code TEXT,
                package_id INTEGER,
                package_name_snapshot TEXT,
                package_price_snapshot INTEGER,
                created_at TEXT
            );
            CREATE TABLE member_links (
                id INTEGER PRIMARY KEY,
                user_id INTEGER,
                username TEXT,
                link TEXT,
                chat_id INTEGER,
                group_name TEXT,
                status TEXT,
                join_date TEXT,
                transaction_code TEXT,
                package_id INTEGER
            );
            CREATE TABLE manual_claims (
                claim_code TEXT PRIMARY KEY,
                package_id INTEGER,
                package_name_snapshot TEXT,
                amount INTEGER,
                owner_id INTEGER,
                status TEXT,
                claimed_user_id INTEGER,
                transaction_code TEXT,
                created_at TEXT,
                updated_at TEXT
            );
            CREATE TABLE vip_entitlements (
                id INTEGER PRIMARY KEY,
                user_id INTEGER,
                package_id INTEGER,
                source TEXT,
                source_ref TEXT,
                status TEXT,
                expires_at TEXT,
                created_at TEXT,
                updated_at TEXT
            );
            """
        )
        conn.executemany(
            "INSERT INTO users VALUES (?,?,?,?,?)",
            [
                (1001, "Budi", "budi_b12", "2024-01-15 10:00:00", "2024-02-01 12:00:00"),
                (1002, "Siti", None, "2024-01-16 10:00:00", "2024-02-02 12:00:00"),
                (1003, "Aji", "aji_b12", "2024-01-17 10:00:00", "2024-02-03 12:00:00"),
            ],
        )
        conn.executemany(
            "INSERT INTO vip_packages VALUES (?,?,?,?,?,?,?)",
            [
                (101, "VIP 30 Hari", 50000, 30, -100111, "https://t.me/+b12finite", 1),
                (102, "VIP Lifetime", 150000, None, -100222, "https://t.me/+b12lifetime", 1),
            ],
        )
        tx_rows = [
            (501, 1001, "single", "VIP 30 Hari", 50000, "approved", "2024-02-01 10:00:00", "B12-501", "self_service"),
            (502, 1002, "single", "VIP Lifetime", 150000, "rejected", "2024-02-02 11:00:00", "B12-502", "self_service"),
            (503, 1003, "single", "VIP 30 Hari", 50000, "pending", "2024-02-03 12:00:00", "B12-503", "self_service"),
        ]
        if duplicate_code:
            tx_rows.append(
                (504, 1001, "single", "VIP 30 Hari", 50000, "rejected", "2024-02-04 12:00:00", "B12-501", "self_service"),
            )
        conn.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?,?,?,?)", tx_rows)
        conn.executemany(
            "INSERT INTO transaction_items VALUES (?,?,?,?,?,?)",
            [
                (601, "B12-501", 101, "VIP 30 Hari", 50000, "2024-02-01 10:00:00"),
                (602, "B12-502", 102, "VIP Lifetime", 150000, "2024-02-02 11:00:00"),
                (603, "B12-503", 101, "VIP 30 Hari", 50000, "2024-02-03 12:00:00"),
            ],
        )
        conn.executemany(
            "INSERT INTO member_links VALUES (?,?,?,?,?,?,?,?,?,?)",
            [
                (701, 1001, "budi_b12", None, -100111, "VIP PREMIUM", "Aktif", "2024-02-01 10:00:00", None, 101),
                (702, 2001, "legacy_b12", None, -100111, "VIP PREMIUM", "Aktif", "2024-02-04 09:00:00", None, None),
                (703, 1002, "siti_b12", None, -999999, "OLD GROUP", "Aktif", "2024-02-02 09:00:00", None, None),
            ],
        )
        conn.executemany(
            "INSERT INTO manual_claims VALUES (?,?,?,?,?,?,?,?,?,?)",
            [
                ("B12-CLAIM-001", 101, "VIP 30 Hari", 50000, 9001, "pending", None, "B12-501", "2024-02-05 10:00:00", "2024-02-05 10:00:00"),
            ],
        )
        conn.executemany(
            "INSERT INTO vip_entitlements VALUES (?,?,?,?,?,?,?,?,?)",
            [
                (801, 1001, 101, "transaction", "B12-501", "active", "2025-03-01 10:00:00", "2024-02-01 10:00:00", "2024-02-01 10:00:00"),
                (802, 1002, 102, "transaction", "B12-502", "active", None, "2024-02-02 11:00:00", "2024-02-02 11:00:00"),
                (803, 1003, 101, "transaction", "B12-OLD", "revoked", "2024-01-01 00:00:00", "2024-01-01 00:00:00", "2024-01-01 00:00:00"),
                (804, 2001, 101, "transaction", "B12-503", "active", "2025-04-01 00:00:00", "2024-02-04 09:00:00", "2024-02-04 09:00:00"),
            ],
        )
        conn.commit()
    finally:
        conn.close()


def _run_importer(monkeypatch, source: str, *extra: str) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["import_payment_sqlite", source, "--naive-timezone", NAIVE_TZ, *extra],
    )
    importer.main()


def _counts() -> dict[str, int]:
    db = SessionLocal()
    try:
        return {
            "users": db.query(PaymentUser).count(),
            "vip_packages": db.query(VipPackage).count(),
            "transactions": db.query(PaymentTransaction).count(),
            "transaction_items": db.query(TransactionItem).count(),
            "member_links": db.query(MemberLink).count(),
            "manual_claims": db.query(ManualClaim).count(),
            "vip_entitlements": db.query(VipEntitlement).count(),
        }
    finally:
        db.close()


def _raw_connection():
    import psycopg

    return psycopg.connect(
        host=_url.host,
        port=_url.port,
        dbname=_url.database,
        user=_url.username,
        password=_url.password,
    )


def _cleanup_roundtrip_rows() -> None:
    db = SessionLocal()
    try:
        for code in ("B12-RT-EXT-001",):
            db.query(TransactionItem).filter(TransactionItem.transaction_code == code).delete(synchronize_session=False)
            db.query(PaymentTransaction).filter(PaymentTransaction.transaction_code == code).delete(synchronize_session=False)
        for user_id in (9101, 9201):
            db.query(PaymentUser).filter(PaymentUser.user_id == user_id).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_01_alembic_fresh_upgrade_head_is_noop_on_rerun():
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))

    command.upgrade(_alembic_config(), "head")

    assert _current_heads() == [HEAD_REVISION]

    existing = _table_names()
    for table in (
        "users",
        "vip_packages",
        "transactions",
        "transaction_items",
        "member_links",
        "manual_claims",
        "vip_entitlements",
    ):
        assert table in existing

    command.upgrade(_alembic_config(), "head")

    assert _current_heads() == [HEAD_REVISION]


def test_02_synthetic_import_preserves_v11_semantics(monkeypatch, tmp_path):
    source = str(tmp_path / "b12_legacy.db")
    _create_synthetic_sqlite(source)

    raw = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        assert raw.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        raw.close()

    size_before = os.path.getsize(source)

    _run_importer(monkeypatch, source, "--replace")

    assert os.path.getsize(source) == size_before
    assert _counts() == EXPECTED_COUNTS

    db = SessionLocal()
    try:
        user = db.get(PaymentUser, 1001)
        assert user is not None
        assert user.username == "budi_b12"
        assert user.join_date == datetime(2024, 1, 15, 3, 0, tzinfo=timezone.utc)

        assert db.get(PaymentUser, 1002) is not None
        assert db.get(PaymentUser, 1002).username is None

        recovered = db.get(PaymentUser, 2001)
        assert recovered is not None
        assert recovered.username == "legacy_b12"

        finite = db.get(VipPackage, 101)
        assert finite is not None
        assert finite.duration_days == 30
        lifetime = db.get(VipPackage, 102)
        assert lifetime is not None
        assert lifetime.duration_days is None

        approved = db.scalar(select(PaymentTransaction).where(PaymentTransaction.transaction_code == "B12-501"))
        assert approved is not None
        assert (approved.id, approved.user_id, approved.status, approved.harga_bayar) == (501, 1001, "approved", 50000)

        rejected = db.scalar(select(PaymentTransaction).where(PaymentTransaction.transaction_code == "B12-502"))
        assert rejected is not None
        assert rejected.status == "rejected"

        pending = db.scalar(select(PaymentTransaction).where(PaymentTransaction.transaction_code == "B12-503"))
        assert pending is not None
        assert pending.status == "pending"

        item = db.scalar(select(TransactionItem).where(TransactionItem.transaction_code == "B12-501"))
        assert item is not None
        assert (item.package_id, item.package_name_snapshot, item.package_price_snapshot) == (101, "VIP 30 Hari", 50000)

        link = db.get(MemberLink, 702)
        assert link is not None
        assert link.package_id == 101

        legacy = db.get(MemberLink, 703)
        assert legacy is not None
        assert legacy.package_id is None

        active_finite = db.get(VipEntitlement, 801)
        assert active_finite is not None
        assert active_finite.status == "active"
        assert active_finite.expires_at is not None

        active_lifetime = db.get(VipEntitlement, 802)
        assert active_lifetime is not None
        assert active_lifetime.expires_at is None

        revoked = db.get(VipEntitlement, 803)
        assert revoked is not None
        assert revoked.status == "revoked"

        claim = db.get(ManualClaim, "B12-CLAIM-001")
        assert claim is not None
        assert claim.status == "pending"
    finally:
        db.close()


def test_03_duplicate_code_rolls_back_without_partial_rows(monkeypatch, tmp_path):
    before = _counts()

    bad_source = str(tmp_path / "b12_legacy_bad.db")
    _create_synthetic_sqlite(bad_source, duplicate_code=True)

    with pytest.raises(Exception):
        _run_importer(monkeypatch, bad_source, "--replace")

    engine.dispose()

    db = SessionLocal()
    try:
        assert db.query(PaymentTransaction).filter(PaymentTransaction.id == 504).count() == 0
        assert db.query(PaymentTransaction).filter(PaymentTransaction.transaction_code == "B12-501").count() == 1
    finally:
        db.close()

    assert _counts() == before


def test_04_import_safety_gates(monkeypatch, tmp_path):
    source = str(tmp_path / "b12_legacy.db")
    _create_synthetic_sqlite(source)

    with pytest.raises(SystemExit):
        _run_importer(monkeypatch, source)

    assert importer.is_b12_rehearsal_target() is True

    from types import SimpleNamespace

    sqlite_engine = SimpleNamespace(
        url=SimpleNamespace(database=":memory:", drivername="sqlite+pysqlite")
    )
    monkeypatch.setattr(importer, "engine", sqlite_engine)
    with pytest.raises(SystemExit):
        importer.verify_target_database()

    prod_engine = SimpleNamespace(
        url=SimpleNamespace(database="viralinmas_prod", drivername="postgresql+psycopg")
    )
    prod_settings = SimpleNamespace(
        app_env="production",
        payment_import_production_database="viralinmas_prod",
        payment_import_allow_production=False,
    )
    monkeypatch.setattr(importer, "engine", prod_engine)
    monkeypatch.setattr(importer, "settings", prod_settings)
    assert importer.is_b12_rehearsal_target() is False
    with pytest.raises(SystemExit):
        importer.verify_target_database()

    missing = str(tmp_path / "b12_missing_table.db")
    _create_synthetic_sqlite(missing)
    missing_conn = sqlite3.connect(missing)
    try:
        missing_conn.execute("DROP TABLE vip_entitlements")
        missing_conn.commit()
    finally:
        missing_conn.close()

    from app.core.config import settings as real_settings
    from app.db.session import engine as real_engine

    monkeypatch.setattr(importer, "engine", real_engine)
    monkeypatch.setattr(importer, "settings", real_settings)
    with pytest.raises(SystemExit):
        _run_importer(monkeypatch, missing, "--replace")

    not_db = str(tmp_path / "b12_not_sqlite.db")
    with open(not_db, "w", encoding="utf-8") as handle:
        handle.write("not a sqlite database")
    with pytest.raises(Exception):
        _run_importer(monkeypatch, not_db, "--replace")


def test_05_shared_roundtrip_external_to_web():
    _cleanup_roundtrip_rows()

    external = _raw_connection()
    try:
        with external.cursor() as cursor:
            cursor.execute(
                "INSERT INTO users (user_id, first_name, username) VALUES (%s, %s, %s)",
                (9101, "External", "ext_b12"),
            )
            cursor.execute(
                "INSERT INTO transactions (user_id, package_type, package_label, harga_bayar, status, transaction_code, source)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (9101, "single", "VIP 30 Hari", 50000, "pending", "B12-RT-EXT-001", "self_service"),
            )
            transaction_id = cursor.fetchone()[0]
            cursor.execute(
                "INSERT INTO transaction_items (transaction_code, package_id, package_name_snapshot, package_price_snapshot)"
                " VALUES (%s, %s, %s, %s)",
                ("B12-RT-EXT-001", 101, "VIP 30 Hari", 50000),
            )
        external.commit()
    finally:
        external.close()

    web = SessionLocal()
    try:
        user = web.get(PaymentUser, 9101)
        assert user is not None
        assert user.first_name == "External"

        tx = web.get(PaymentTransaction, transaction_id)
        assert tx is not None
        assert tx.transaction_code == "B12-RT-EXT-001"
        assert tx.user_id == 9101
        assert tx.status == "pending"

        item = web.scalar(
            select(TransactionItem).where(TransactionItem.transaction_code == "B12-RT-EXT-001")
        )
        assert item is not None
        assert (item.package_id, item.package_name_snapshot, item.package_price_snapshot) == (101, "VIP 30 Hari", 50000)
    finally:
        web.close()


def test_06_shared_roundtrip_web_to_external():
    web = SessionLocal()
    try:
        user = web.get(PaymentUser, 9101)
        assert user is not None
        user.first_name = "External Updated Via Web"
        web.commit()
    finally:
        web.close()

    external = _raw_connection()
    try:
        with external.cursor() as cursor:
            cursor.execute("SELECT first_name, username FROM users WHERE user_id = %s", (9101,))
            row = cursor.fetchone()
        assert row == ("External Updated Via Web", "ext_b12")
    finally:
        external.close()

    _cleanup_roundtrip_rows()


def test_07_postgres_session_isolation_boundaries():
    seed = SessionLocal()
    try:
        seed.add(PaymentUser(user_id=9201, first_name="Isolation Seed"))
        seed.commit()
    finally:
        seed.close()

    try:
        session_a = SessionLocal()
        session_b = SessionLocal()
        try:
            row_a = session_a.get(PaymentUser, 9201)
            assert row_a is not None
            row_a.first_name = "Isolation Uncommitted"
            session_a.flush()

            row_b = session_b.get(PaymentUser, 9201)
            assert row_b is not None
            assert row_b.first_name == "Isolation Seed"

            session_a.commit()
        finally:
            session_b.close()
            session_a.close()

        session_c = SessionLocal()
        try:
            row_c = session_c.get(PaymentUser, 9201)
            assert row_c is not None
            assert row_c.first_name == "Isolation Uncommitted"
        finally:
            session_c.close()
    finally:
        cleanup = SessionLocal()
        try:
            cleanup.query(PaymentUser).filter(PaymentUser.user_id == 9201).delete(synchronize_session=False)
            cleanup.commit()
        finally:
            cleanup.close()


def test_08_transaction_roundtrip_invariants():
    db = SessionLocal()
    try:
        with pytest.raises(IntegrityError):
            db.add(
                PaymentTransaction(
                    user_id=1003,
                    package_type="single",
                    package_label="VIP 30 Hari",
                    harga_bayar=50000,
                    status="pending",
                    transaction_code="B12-SECOND-ACTIVE",
                    source="self_service",
                )
            )
            db.flush()
    finally:
        db.rollback()
        db.close()

    verify = SessionLocal()
    try:
        assert verify.query(PaymentTransaction).filter(PaymentTransaction.transaction_code == "B12-SECOND-ACTIVE").count() == 0
        pending = verify.scalar(select(PaymentTransaction).where(PaymentTransaction.transaction_code == "B12-503"))
        assert pending is not None
        assert pending.status == "pending"
        assert pending.harga_bayar == 50000
    finally:
        verify.close()


def test_09_sequences_advance_past_imported_max_ids():
    db = SessionLocal()
    try:
        package = VipPackage(nama="B12 Sequence", harga=1000, duration_days=7, group_id=-100911)
        db.add(package)
        db.flush()
        assert package.id > 102

        tx = PaymentTransaction(
            user_id=1001,
            package_type="single",
            package_label="B12 Sequence",
            harga_bayar=1000,
            status="rejected",
            transaction_code="B12-SEQ-001",
            source="self_service",
        )
        db.add(tx)
        db.flush()
        assert tx.id > 503

        item = TransactionItem(
            transaction_code="B12-SEQ-001",
            package_id=package.id,
            package_name_snapshot="B12 Sequence",
            package_price_snapshot=1000,
        )
        db.add(item)
        db.flush()
        assert item.id > 603

        link = MemberLink(user_id=1001, status="Nonaktif", package_id=package.id)
        db.add(link)
        db.flush()
        assert link.id > 703

        entitlement = VipEntitlement(user_id=1001, package_id=package.id, status="revoked")
        db.add(entitlement)
        db.flush()
        assert entitlement.id > 804

        db.rollback()
    finally:
        db.close()


def test_10_shared_schema_contract_guards_payment_tables():
    inspector = inspect(engine)

    columns = {column["name"]: column for column in inspector.get_columns("users")}
    assert columns["user_id"]["nullable"] is False

    tx_columns = {column["name"]: column for column in inspector.get_columns("transactions")}
    for name in ("id", "user_id", "status", "transaction_code"):
        assert name in tx_columns

    item_columns = {column["name"]: column for column in inspector.get_columns("transaction_items")}
    for name in ("transaction_code", "package_id", "package_name_snapshot"):
        assert name in item_columns

    link_columns = {column["name"]: column for column in inspector.get_columns("member_links")}
    for name in ("user_id", "package_id"):
        assert name in link_columns

    entitlement_columns = {column["name"]: column for column in inspector.get_columns("vip_entitlements")}
    for name in ("user_id", "package_id", "status", "expires_at"):
        assert name in entitlement_columns

    tx_indexes = {index["name"] for index in inspector.get_indexes("transactions")}
    assert "ux_transactions_transaction_code" in tx_indexes
    assert "ux_transactions_one_active_per_user" in tx_indexes

    item_constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("transaction_items")}
    assert "uq_transaction_items_transaction_package" in item_constraints

    link_indexes = {index["name"] for index in inspector.get_indexes("member_links")}
    assert "ux_member_links_transaction_package_active" in link_indexes

    entitlement_constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("vip_entitlements")}
    assert "uq_vip_entitlements_user_package" in entitlement_constraints
