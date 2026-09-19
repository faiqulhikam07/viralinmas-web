"""Phase 2A operations PostgreSQL integration tests.

Gated behind OPS_POSTGRES_TEST=1. Uses a dedicated disposable PostgreSQL
(viralinmas_ops_test on 127.0.0.1:55446, loopback only). All Telegram
execution flags must be explicitly false — see ops_postgres_guard.py.

Proves the PG-specific behavior SQLite cannot:

  1. migration chain applies cleanly from base to head (real DDL incl.
     PG enums and the partial unique index)
  2. the partial unique index is genuinely partial: resolve-then-retrigger
     creates a fresh alert instead of hitting a unique violation
  3. concurrent trigger_alert from two sessions dedupes to exactly one row
  4. enum storage uses member names (repo convention)
"""

import os

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ops_postgres_guard import assert_safe_ops_test_database  # noqa: E402


if os.getenv("OPS_POSTGRES_TEST") != "1":
    pytest.skip(
        "Operations PostgreSQL tests require OPS_POSTGRES_TEST=1",
        allow_module_level=True,
    )

assert_safe_ops_test_database()

from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import AdminRole, AdminUser, AuditLog  # noqa: E402
from app.models.operations import (  # noqa: E402
    AlertSeverity,
    AlertStatus,
    HealthComponent,
    HealthStatus,
    OperationalAlert,
)
from app.services import operations_service as svc  # noqa: E402


def _migration_head() -> str:
    """Resolve the expected Alembic head from migration metadata.

    The disposable DB is upgraded to ``head`` by the operator session;
    deriving the expected revision from migration metadata (instead of
    hardcoding it) keeps this guard correct when future milestones append
    revisions to the chain.
    """
    backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = Config(str(os.path.join(backend_root, "alembic.ini")))
    cfg.set_main_option("script_location", str(os.path.join(backend_root, "migrations")))
    head = ScriptDirectory.from_config(cfg).get_heads()[0]
    assert head, "Alembic migration metadata exposes no head revision."
    return head


def _owner(db: Session) -> AdminUser:
    user = db.scalar(select(AdminUser).where(AdminUser.id == 970))
    if user is None:
        user = AdminUser(
            id=970, username="ops-pg-owner", password_hash="x",
            role=AdminRole.OWNER, is_active=True,
        )
        db.add(user)
        db.commit()
    return user


def _cleanup_tables(db: Session) -> None:
    db.execute(text("DELETE FROM operational_incidents"))
    db.execute(text("DELETE FROM operational_alerts"))
    db.execute(text("DELETE FROM health_components"))
    db.execute(text("DELETE FROM audit_logs"))
    db.execute(text("DELETE FROM admin_users"))
    db.commit()


@pytest.fixture()
def dbs():
    db = SessionLocal()
    db2 = SessionLocal()
    try:
        _cleanup_tables(db)
        yield db, db2
    finally:
        db.close()
        db2.close()


def test_migration_head_reached():
    """The chain (incl. the operations migration) is at head on this DB."""
    current = text("SELECT version_num FROM alembic_version")
    with engine.connect() as conn:
        version = conn.execute(current).scalar()
    assert version == _migration_head()


def test_partial_index_is_genuinely_partial(dbs):
    """Resolve then re-trigger must create a fresh alert (no unique error)."""
    db, _ = dbs
    owner = _owner(db)
    alert, created = svc.trigger_alert(
        db, source="disk", title="Disk 90%",
        severity=AlertSeverity.CRITICAL, fingerprint="disk_90",
    )
    assert created is True
    svc.resolve_alert(db, alert.id, owner, resolution_note="cleaned")

    alert2, created2 = svc.trigger_alert(
        db, source="disk", title="Disk 90%",
        severity=AlertSeverity.CRITICAL, fingerprint="disk_90",
    )
    assert created2 is True
    assert alert2.id != alert.id
    assert alert2.status == AlertStatus.ACTIVE

    # And the two rows may coexist resolved + active under the partial index.
    rows = db.scalars(
        select(OperationalAlert).where(OperationalAlert.source == "disk")
    ).all()
    assert len(rows) == 2
    statuses = {r.status for r in rows}
    assert statuses == {AlertStatus.RESOLVED, AlertStatus.ACTIVE}


def test_partial_index_rejects_two_active_same_fingerprint(dbs):
    """Two ACTIVE rows with the same fingerprint are mutually exclusive."""
    db, _ = dbs
    svc.trigger_alert(db, source="q", title="Backlog", fingerprint="q_backlog")
    db.add(OperationalAlert(
        source="q", fingerprint="q_backlog", title="Backlog twin",
        severity=AlertSeverity.WARNING, status=AlertStatus.ACTIVE,
        occurrence_count=1,
    ))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_concurrent_trigger_alert_dedupes_to_one_row(dbs):
    """Two sessions racing the same fingerprint -> exactly one alert row."""
    db, db2 = dbs

    from threading import Barrier, Thread

    barrier = Barrier(2)
    results: list[tuple[bool, int | None]] = []
    errors: list[Exception] = []

    def _fire(session):
        try:
            barrier.wait(timeout=10)
            alert, created = svc.trigger_alert(
                session, source="race", title="Race condition",
                severity=AlertSeverity.WARNING, fingerprint="race_fp",
            )
            results.append((created, alert.id))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = Thread(target=_fire, args=(db,))
    t2 = Thread(target=_fire, args=(db2,))
    t1.start()
    t2.start()
    t1.join(15)
    t2.join(15)

    assert not errors, f"concurrent trigger failed: {errors!r}"
    assert len(results) == 2

    rows = db.scalars(
        select(OperationalAlert).where(OperationalAlert.source == "race")
    ).all()
    assert len(rows) == 1
    # Exactly one claim wins creation; the other takes the dedupe path.
    created_count = sum(1 for created, _ in results if created)
    assert created_count == 1
    total_occurrences = rows[0].occurrence_count
    assert total_occurrences >= 1


def test_health_component_upsert_one_row(dbs):
    db, _ = dbs
    for _ in range(4):
        svc.record_component_health(
            db, "bot:payment", "bot", status=HealthStatus.UNHEALTHY
        )
    rows = db.scalars(
        select(HealthComponent).where(HealthComponent.component_key == "bot:payment")
    ).all()
    assert len(rows) == 1
    assert rows[0].consecutive_failures == 4
    # Health-alert coupling: exactly one active critical alert.
    alerts = db.scalars(
        select(OperationalAlert).where(OperationalAlert.source == "bot:payment")
    ).all()
    assert len(alerts) == 1
    assert alerts[0].severity == AlertSeverity.CRITICAL


def test_enum_values_stored_as_member_names(dbs):
    """Repo convention: native PG enums persist member names."""
    db, _ = dbs
    svc.record_component_health(
        db, "api:main", "api", status=HealthStatus.DEGRADED
    )
    with engine.connect() as conn:
        stored = conn.execute(
            text("SELECT status FROM health_components WHERE component_key = 'api:main'")
        ).scalar()
    assert stored == "DEGRADED"


def test_incident_unique_number(dbs):
    db, _ = dbs
    owner = _owner(db)
    svc.create_incident(db, title="a", source="ops", admin_user=owner)
    svc.create_incident(db, title="b", source="ops", admin_user=owner)
    numbers = db.execute(
        text("SELECT incident_number FROM operational_incidents ORDER BY id")
    ).scalars().all()
    assert len(numbers) == 2
    assert len(set(numbers)) == 2
    assert all(n.startswith("INC-") for n in numbers)
