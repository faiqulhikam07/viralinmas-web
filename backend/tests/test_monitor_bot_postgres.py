"""Monitor Bot delivery PostgreSQL proof (MON-008).

Gated behind MONITOR_POSTGRES_TEST=1. Uses the dedicated disposable
operations instance (viralinmas_ops_test on 127.0.0.1:55446, loopback
only) — same contract as ops_postgres_guard.py. All Telegram execution
flags must be explicitly false.

Proves the PG-specific behavior SQLite cannot:
  1. migration chain applies cleanly to the new head (real DDL incl.
     the monitor_delivery_status enum + unique index)
  2. the (alert_id, chat_id) unique index is genuinely unique
  3. enum storage uses member names (repo convention)
"""

import os

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from monitor_postgres_guard import assert_safe_monitor_test_database  # noqa: E402


if os.getenv("MONITOR_POSTGRES_TEST") != "1":
    pytest.skip(
        "Monitor PostgreSQL tests require MONITOR_POSTGRES_TEST=1",
        allow_module_level=True,
    )

assert_safe_monitor_test_database()

from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import AdminRole, AdminUser  # noqa: E402
from app.models.operations import (  # noqa: E402
    AlertSeverity,
    MonitorAlertDelivery,
    MonitorDeliveryStatus,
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


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        session.execute(text("DELETE FROM monitor_alert_deliveries"))
        session.execute(
            text("DELETE FROM operational_alerts WHERE source = 'monitor-pg'")
        )
        session.commit()
        yield session
    finally:
        session.close()


def test_migration_head_reached():
    """The chain (incl. the monitor deliveries migration) is at head."""
    with engine.connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == _migration_head()


def test_delivery_unique_per_alert_chat(db: Session):
    alert, _ = svc.trigger_alert(
        db, source="monitor-pg", title="PG proof",
        severity=AlertSeverity.CRITICAL, fingerprint="pg_fp",
    )
    db.add(MonitorAlertDelivery(
        alert_id=alert.id, chat_id=9001,
        status=MonitorDeliveryStatus.SENT, attempt_count=1,
    ))
    db.commit()
    db.add(MonitorAlertDelivery(
        alert_id=alert.id, chat_id=9001,
        status=MonitorDeliveryStatus.SENT, attempt_count=1,
    ))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_enum_values_stored_as_member_names(db: Session):
    """Repo convention: native PG enums persist member names."""
    alert, _ = svc.trigger_alert(
        db, source="monitor-pg", title="PG enum proof",
        severity=AlertSeverity.WARNING, fingerprint="pg_enum_fp",
    )
    db.add(MonitorAlertDelivery(
        alert_id=alert.id, chat_id=9002,
        status=MonitorDeliveryStatus.AMBIGUOUS, attempt_count=1,
    ))
    db.commit()
    with engine.connect() as conn:
        stored = conn.execute(
            text("SELECT status FROM monitor_alert_deliveries WHERE chat_id = 9002")
        ).scalar()
    assert stored == "AMBIGUOUS"


def test_same_alert_two_chats_allowed(db: Session):
    alert, _ = svc.trigger_alert(
        db, source="monitor-pg", title="PG multi-chat",
        severity=AlertSeverity.CRITICAL, fingerprint="pg_multi_fp",
    )
    db.add(MonitorAlertDelivery(
        alert_id=alert.id, chat_id=9001,
        status=MonitorDeliveryStatus.SENT, attempt_count=1,
    ))
    db.add(MonitorAlertDelivery(
        alert_id=alert.id, chat_id=9002,
        status=MonitorDeliveryStatus.SENT, attempt_count=1,
    ))
    db.commit()
    rows = db.scalars(
        select(MonitorAlertDelivery).where(MonitorAlertDelivery.alert_id == alert.id)
    ).all()
    assert len(rows) == 2
