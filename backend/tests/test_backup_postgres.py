"""Phase 2B real PostgreSQL backup/restore proof (OPS-004/005/006).

Gated behind OPS_BACKUP_POSTGRES_TEST=1. Uses TWO dedicated disposable
PostgreSQL instances (never B11/B12, never production):

  backup source : 127.0.0.1:55447 / viralinmas_ops_backup_test / viralinmas_ops_backup
  restore target: 127.0.0.1:55448 / viralinmas_ops_restore_test / viralinmas_ops_restore

Proof: real pg_dump custom-format -> checksum -> destroy target schema ->
pg_restore -> alembic revision + row-count + ORM smoke invariants -> the same
drill run twice (reset contract). All credentials arrive via OPS_BACKUP_*
environment variables supplied by the operator session; never committed.
"""

import os
import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select, text

from ops_backup_postgres_guard import assert_safe_backup_test_database  # noqa: E402


if os.getenv("OPS_BACKUP_POSTGRES_TEST") != "1":
    pytest.skip(
        "Backup PostgreSQL tests require OPS_BACKUP_POSTGRES_TEST=1",
        allow_module_level=True,
    )

# Source DB identity must satisfy the dedicated disposable contract.
assert_safe_backup_test_database()

from app.core.config import settings as app_settings  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import AdminRole, AdminUser  # noqa: E402
from app.models.operations import BackupRecord, BackupStatus  # noqa: E402
from app.services import backup_service as bs  # noqa: E402


BACKUP_URL = app_settings.database_url  # guarded above: dedicated 55447 source

RESTORE_URL = os.environ["OPS_RESTORE_DATABASE_URL"]
# The service reads the binaries from settings (BACKUP_PG_*_BIN env); the
# probe must use the exact same binaries the drill will execute.
RESTORE_BIN = app_settings.backup_pg_restore_bin
DUMP_BIN = app_settings.backup_pg_dump_bin

if "viralinmas_ops_restore_test" not in RESTORE_URL:
    pytest.fail("OPS_RESTORE_DATABASE_URL must point at the dedicated restore instance.")


def _pg_tools_available() -> bool:
    import subprocess

    for binary, default_tool in (
        (DUMP_BIN, "pg_dump"),
        (RESTORE_BIN, "pg_restore"),
    ):
        if binary.startswith("docker:"):
            docker_target = binary[len("docker:"):]
            if ":" in docker_target:
                container, tool = docker_target.split(":", 1)
            else:
                container, tool = docker_target, default_tool
            argv = ["docker", "exec", container, tool, "--version"]
        else:
            argv = [binary, "--version"]
        try:
            subprocess.run(argv, capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return False
    return True


pytestmark = pytest.mark.skipif(
    not _pg_tools_available(),
    reason="pg_dump/pg_restore not on PATH",
)


def _alembic_config() -> Config:
    backend_root = Path(__file__).resolve().parents[1]
    config = Config(str(backend_root / "alembic.ini"))
    config.set_main_option("script_location", str(backend_root / "migrations"))
    return config


def _migration_head() -> str:
    """Resolve the expected Alembic head from migration metadata.

    The fixture upgrades the disposable source to ``head``; deriving the
    expected revision from migration metadata (instead of hardcoding it)
    keeps these guards correct when future milestones append revisions to
    the chain - the same pattern used by the B09B/B12 guards.
    """
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(_alembic_config())
    head = script.get_heads()[0]
    assert head, "Alembic migration metadata exposes no head revision."
    return head


@pytest.fixture(scope="module", autouse=True)
def fresh_backup_source_schema():
    """Reset only the guard-approved disposable source and migrate to head."""
    engine.dispose()
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(_alembic_config(), "head")
    yield
    engine.dispose()


@pytest.fixture()
def dbs(tmp_path):
    db = SessionLocal()
    try:
        yield db, tmp_path
    finally:
        db.close()


def _seed_minimal(db) -> int:
    """One representative admin row so restore proof has data to verify."""
    existing = db.scalar(select(AdminUser).where(AdminUser.id == 980))
    if existing is None:
        db.add(AdminUser(
            id=980, username="backup-proof-owner", password_hash="x",
            role=AdminRole.OWNER, is_active=True,
        ))
        db.commit()
    return int(db.scalar(text("SELECT count(*) FROM admin_users")))


def _target_admin_count() -> int:
    from sqlalchemy import create_engine

    eng = create_engine(bs._sync_engine_url(RESTORE_URL))
    try:
        with eng.connect() as conn:
            return int(conn.execute(text("SELECT count(*) FROM admin_users")).scalar())
    finally:
        eng.dispose()


def test_00_fresh_source_is_at_backup_migration_head():
    with engine.connect() as connection:
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
        size_type = connection.execute(text(
            "SELECT data_type FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name='backup_records' "
            "AND column_name='size_bytes'"
        )).scalar()
    assert revision == _migration_head()
    assert size_type == "bigint"


def test_full_backup_restore_drill(dbs):
    db, tmp_path = dbs

    source_count = _seed_minimal(db)

    # --- real backup (uses REAL pg_dump) ---
    result = bs.create_postgres_backup(
        db, database_url=BACKUP_URL, output_dir=str(tmp_path), app_env="test",
    )
    record = result.record
    assert record.status == BackupStatus.COMPLETED
    assert record.size_bytes > 1000  # a real custom-format dump of this schema
    assert result.dump_path is not None and result.dump_path.is_file()
    assert record.checksum_sha256 == bs._sha256_file(result.dump_path)
    assert record.alembic_revision == _migration_head()

    # --- verify checksum roundtrip ---
    verified = bs.verify_postgres_backup(db, backup_key=record.backup_key, output_dir=str(tmp_path))
    assert verified.verified_at is not None

    # --- corrupt the dump: verification must refuse ---
    corrupt_copy = tmp_path / f"corrupted-{record.backup_key}.dump"
    corrupt_copy.write_bytes(result.dump_path.read_bytes()[:-64] + b"\x00" * 64)
    sha_path = tmp_path / f"{record.backup_key}.sha256"
    original_bytes = result.dump_path.read_bytes()
    result.dump_path.write_bytes(corrupt_copy.read_bytes())
    with pytest.raises(ValueError, match="Checksum mismatch"):
        bs.verify_postgres_backup(db, backup_key=record.backup_key, output_dir=str(tmp_path))
    result.dump_path.write_bytes(original_bytes)  # restore good artifact

    # --- off-server provider roundtrip on the real dump ---
    provider = bs.FilesystemBackupProvider(tmp_path / "offserver")
    assert provider.upload(
        key=record.backup_key,
        filename=record.filename,
        data=original_bytes,
        checksum_sha256=record.checksum_sha256,
    ) is True
    assert provider.verify(
        key=record.backup_key, filename=record.filename,
        checksum_sha256=record.checksum_sha256,
    ) is True

    # --- restore drill x2 (reset contract): REAL pg_restore ---
    # Docker remains an explicit option for server/client version matching,
    # but local PostgreSQL binaries are the default so the proof is portable
    # on Windows/Linux without requiring a container runtime.
    restore_binary = os.environ.get("OPS_RESTORE_PG_RESTORE_BIN", "").strip()
    if not restore_binary:
        restore_container = os.environ.get("OPS_RESTORE_CONTAINER", "").strip()
        restore_binary = (
            f"docker:{restore_container}"
            if restore_container
            else RESTORE_BIN
        )
    if not restore_binary:
        restore_binary = "pg_restore"
    drill_settings = app_settings.model_copy(update={
        "database_url": BACKUP_URL,
        "restore_drill_database_url": RESTORE_URL,
        "restore_drill_db_host": "127.0.0.1",
        "restore_drill_db_port": 55448,
        "restore_drill_db_name": "viralinmas_ops_restore_test",
        "restore_drill_db_user": "viralinmas_ops_restore",
        "backup_pg_restore_bin": restore_binary,
    })

    from app.services import backup_service as bs_mod

    # A corrupt artifact with internally consistent checksum metadata must
    # still fail at pg_restore and must not mark the drill successful.
    manifest_path = tmp_path / f"{record.backup_key}.json"
    sha_path = tmp_path / f"{record.backup_key}.sha256"
    original_manifest = manifest_path.read_text(encoding="utf-8")
    original_sha = sha_path.read_text(encoding="utf-8")
    corrupt_bytes = b"not-a-postgresql-custom-dump"
    corrupt_checksum = __import__("hashlib").sha256(corrupt_bytes).hexdigest()
    result.dump_path.write_bytes(corrupt_bytes)
    sha_path.write_text(
        f"{corrupt_checksum}  {record.filename}\n", encoding="utf-8"
    )
    corrupt_manifest = json.loads(original_manifest)
    corrupt_manifest["checksum_sha256"] = corrupt_checksum
    manifest_path.write_text(json.dumps(corrupt_manifest), encoding="utf-8")
    record.checksum_sha256 = corrupt_checksum
    db.commit()

    corrupt_result = _run_drill_with_overrides(
        db,
        backup_key=record.backup_key,
        output_dir=str(tmp_path),
        app_settings_override=drill_settings,
    )
    assert corrupt_result.ok is False
    assert corrupt_result.invariants["restore_exit_success"] is False
    db.refresh(record)
    assert record.restore_tested_at is None
    assert record.metadata_json["last_restore_drill"]["status"] == "failed"
    assert record.metadata_json["last_restore_drill"]["target_database"] == (
        "viralinmas_ops_restore_test"
    )

    result.dump_path.write_bytes(original_bytes)
    sha_path.write_text(original_sha, encoding="utf-8")
    manifest_path.write_text(original_manifest, encoding="utf-8")
    record.checksum_sha256 = bs._sha256_file(result.dump_path)
    db.commit()

    for attempt in (1, 2):
        result_drill = _run_drill_with_overrides(
            db,
            backup_key=record.backup_key,
            output_dir=str(tmp_path),
            app_settings_override=drill_settings,
        )
        assert result_drill.ok, f"attempt {attempt}: {result_drill.failures}"
        assert result_drill.invariants["restore_exit_success"] is True
        assert result_drill.invariants["alembic_revision_present"] is True
        assert result_drill.invariants["admin_users_readable"] is True
        assert result_drill.alembic_revision == _migration_head()
        assert _target_admin_count() == source_count

    # restore_tested_at recorded on the BackupRecord
    db.expire_all()
    refreshed = db.scalar(select(BackupRecord).where(BackupRecord.id == record.id))
    assert refreshed.restore_tested_at is not None
    assert refreshed.metadata_json["last_restore_drill"]["status"] == "passed"
    assert all(refreshed.metadata_json["last_restore_drill"]["invariants"].values())


def _run_drill_with_overrides(db, *, backup_key, output_dir, app_settings_override):
    """Run run_restore_drill with the module's settings object swapped."""
    from app.services import backup_service as bs_mod

    original_settings = bs_mod.settings
    bs_mod.settings = app_settings_override
    try:
        return bs_mod.run_restore_drill(
            db, backup_key=backup_key, output_dir=output_dir, app_env="test",
        )
    finally:
        bs_mod.settings = original_settings


def test_99_data_bearing_downgrade_fails_closed_then_clean_roundtrip():
    with engine.connect() as connection:
        before = int(connection.execute(text("SELECT count(*) FROM backup_records")).scalar())
    assert before > 0

    with pytest.raises(RuntimeError, match="Refusing downgrade"):
        command.downgrade(_alembic_config(), "a3f6c9b2d5e8")

    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == _migration_head()
        assert int(connection.execute(text("SELECT count(*) FROM backup_records")).scalar()) == before

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM backup_records"))

    command.downgrade(_alembic_config(), "a3f6c9b2d5e8")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "a3f6c9b2d5e8"
        assert connection.execute(text("SELECT to_regclass('public.backup_records')")).scalar() is None

    command.upgrade(_alembic_config(), "head")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == _migration_head()
