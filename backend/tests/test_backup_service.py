"""Phase 2B backup service unit tests (OPS-004/005/006 safety contract).

SQLite in-memory for records + tmp_path for artifacts; real pg_dump/pg_restore
behavior is proven separately in test_backup_postgres.py.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import BigInteger, Integer, MetaData, create_engine, select, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import JSON

from app.models import AdminRole, AdminUser, AuditLog
from app.models.bot_registry import BotRegistry
from app.models.operations import (
    AlertSeverity,
    BackupRecord,
    BackupStatus,
    HealthComponent,
    OperationalAlert,
    OperationalIncident,
)
from app.services import backup_service as bs


_REAL_VERIFY_CONNECTED_IDENTITY = bs._verify_connected_database_identity


KEEP_TABLES = {
    "admin_users", "audit_logs", "bot_registry",
    "health_components", "operational_alerts", "operational_incidents",
    "backup_records",
}


def _engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # Build an isolated MetaData copy. Reusing the shared Base metadata here
    # would permanently drop every non-operational table from the global model
    # registry for the rest of the pytest session, breaking later suites that
    # derive their own schema from the production models.
    metadata = MetaData()
    for model in (AdminUser, AuditLog, BotRegistry, HealthComponent, OperationalAlert, OperationalIncident, BackupRecord):
        model.__table__.to_metadata(metadata)
    for name in [n for n in metadata.tables if n not in KEEP_TABLES]:
        metadata.remove(metadata.tables[name])
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    ops_table = metadata.tables["operational_alerts"]
    ops_table.indexes = {
        ix for ix in ops_table.indexes
        if ix.dialect_options["postgresql"].get("where") is None
    }
    metadata.create_all(engine)
    return engine


@pytest.fixture()
def db():
    engine = _engine()
    session = Session(engine, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


URL_OK = "postgresql+psycopg://ops_user:secret_password@127.0.0.1:55447/ops_db"


@pytest.fixture(autouse=True)
def safe_backup_contract(monkeypatch):
    """All service tests use one explicit disposable source identity."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "backup_source_db_host", "127.0.0.1")
    monkeypatch.setattr(settings, "backup_source_db_port", 55447)
    monkeypatch.setattr(settings, "backup_source_db_name", "ops_db")
    monkeypatch.setattr(settings, "backup_source_db_user", "ops_user")
    monkeypatch.setattr(settings, "backup_source_allowed_hosts", "127.0.0.1,localhost")
    monkeypatch.setattr(
        settings,
        "backup_forbidden_db_names",
        "viralinmas,viralinmas_production,postgres",
    )
    monkeypatch.setattr(bs, "_verify_connected_database_identity", lambda url, identity: "127.0.0.1")
    monkeypatch.setattr(bs, "_current_alembic_revision", lambda url: "b7c4d1e9f2a3")
    monkeypatch.setattr(bs, "_backup_row_counts", lambda url: {"admin_users": 0, "operational_alerts": 0})


# ==========================================
# OPS-004 — BACKUP GUARDS + MANIFEST
# ==========================================


class TestIdentityParsing:
    def test_parse_valid(self):
        identity = bs.parse_database_identity(URL_OK)
        assert identity.database == "ops_db"
        assert identity.host == "127.0.0.1"
        assert identity.port == 55447
        assert identity.user == "ops_user"

    def test_password_never_in_identity(self):
        identity = bs.parse_database_identity(URL_OK)
        assert "secret_password" not in identity.safe_label()

    def test_refuses_non_postgres(self):
        with pytest.raises(ValueError, match="PostgreSQL"):
            bs.parse_database_identity("mysql://u:p@h/db")

    def test_refuses_unparseable(self):
        with pytest.raises(ValueError):
            bs.parse_database_identity("not a url")

    def test_source_requires_exact_configured_identity(self):
        identity = bs.parse_database_identity(URL_OK)
        errors = bs.validate_backup_source(
            source_identity=identity,
            expected_host="127.0.0.1",
            expected_port=55447,
            expected_database="wrong_db",
            expected_user="ops_user",
            allowed_hosts="127.0.0.1",
            forbidden_db_names="postgres,viralinmas_production",
            app_env="test",
        )
        assert any("name" in error for error in errors)

    def test_source_refuses_incomplete_contract_and_production(self):
        identity = bs.parse_database_identity(URL_OK)
        errors = bs.validate_backup_source(
            source_identity=identity,
            expected_host="",
            expected_port=0,
            expected_database="",
            expected_user="",
            allowed_hosts="",
            forbidden_db_names="postgres",
            app_env="production",
        )
        assert any("incomplete" in error for error in errors)
        assert any("APP_ENV" in error for error in errors)
        assert any("allowlist" in error for error in errors)

    def test_source_refuses_implicit_port(self):
        identity = bs.parse_database_identity("postgresql://ops_user:pw@127.0.0.1/ops_db")
        errors = bs.validate_backup_source(
            source_identity=identity,
            expected_host="127.0.0.1",
            expected_port=5432,
            expected_database="ops_db",
            expected_user="ops_user",
            allowed_hosts="127.0.0.1",
            forbidden_db_names="postgres",
            app_env="test",
        )
        assert any("port explicitly" in error for error in errors)

    def test_connected_identity_mismatch_is_refused(self, monkeypatch):
        engine = MagicMock()
        connection = engine.connect.return_value.__enter__.return_value
        connection.execute.return_value.one.return_value = (
            "wrong_db", "ops_user", "127.0.0.1/32", 5432,
        )
        monkeypatch.setattr("sqlalchemy.create_engine", lambda url: engine)

        with pytest.raises(ValueError, match="does not match"):
            _REAL_VERIFY_CONNECTED_IDENTITY(
                URL_OK, bs.parse_database_identity(URL_OK)
            )

    def test_connected_public_server_address_is_refused(self, monkeypatch):
        engine = MagicMock()
        connection = engine.connect.return_value.__enter__.return_value
        connection.execute.return_value.one.return_value = (
            "ops_db", "ops_user", "8.8.8.8/32", 5432,
        )
        monkeypatch.setattr("sqlalchemy.create_engine", lambda url: engine)

        with pytest.raises(ValueError, match="not local/private"):
            _REAL_VERIFY_CONNECTED_IDENTITY(
                URL_OK, bs.parse_database_identity(URL_OK)
            )


class TestPathSafety:
    def test_backup_dir_fail_closed_when_unset(self, monkeypatch):
        from app.core.config import settings

        monkeypatch.setattr(settings, "backup_output_dir", "")
        with pytest.raises(ValueError, match="BACKUP_OUTPUT_DIR"):
            bs.backup_dir()

    def test_backup_dir_refuses_root(self, monkeypatch):
        from app.core.config import settings

        monkeypatch.setattr(settings, "backup_output_dir", "C:\\" if Path("C:\\").exists() else "/")
        with pytest.raises(ValueError, match="root"):
            bs.backup_dir()

    def test_backup_dir_refuses_repository_and_override(self):
        unsafe = bs.REPOSITORY_ROOT / "managed-backups"
        with pytest.raises(ValueError, match="outside the Git repository"):
            bs.backup_dir(str(unsafe))

    def test_safe_path_refuses_traversal(self, monkeypatch, tmp_path):
        from app.core.config import settings

        monkeypatch.setattr(settings, "backup_output_dir", str(tmp_path))
        for bad in ("../backup-20260917-000000.dump", "sub/backup-20260917-000000.dump", "..\\backup-20260917-000000.dump"):
            with pytest.raises(ValueError):
                bs.safe_backup_path(bad)

    def test_safe_path_refuses_unmanaged_names(self, monkeypatch, tmp_path):
        from app.core.config import settings

        monkeypatch.setattr(settings, "backup_output_dir", str(tmp_path))
        for bad in ("backup.json", "backup-2026-0000.dump", "backup-20260917-000000.exe", "readme.txt"):
            with pytest.raises(ValueError):
                bs.safe_backup_path(bad)

    def test_safe_path_accepts_managed(self, monkeypatch, tmp_path):
        from app.core.config import settings

        monkeypatch.setattr(settings, "backup_output_dir", str(tmp_path))
        path = bs.safe_backup_path("backup-20260917-101500.dump")
        assert path.parent == tmp_path.resolve()


class TestSubprocessSecretSafety:
    def test_password_is_env_only_never_argv(self, monkeypatch):
        captured = {}

        def fake_run(argv, **kwargs):
            captured["argv"] = argv
            captured["env"] = kwargs["env"]
            return __import__("subprocess").CompletedProcess(argv, 0, "", "")

        monkeypatch.setattr(bs.subprocess, "run", fake_run)
        bs._run_tool(["pg_dump", "--format=custom"], database_url=URL_OK)

        assert "secret_password" not in " ".join(captured["argv"])
        assert captured["env"]["PGPASSWORD"] == "secret_password"


class TestBackupCreation:
    def test_production_env_refused(self, db, tmp_path, monkeypatch):
        with pytest.raises(ValueError, match="production"):
            bs.create_postgres_backup(
                db, database_url=URL_OK, output_dir=str(tmp_path),
                app_env="production",
            )
        # Refusal happens BEFORE any record is created.
        assert db.scalar(select(func.count()).select_from(BackupRecord)) == 0

    def test_unset_output_dir_refused(self, db, monkeypatch):
        from app.core.config import settings

        monkeypatch.setattr(settings, "backup_output_dir", "")
        with pytest.raises(ValueError, match="BACKUP_OUTPUT_DIR"):
            bs.create_postgres_backup(
                db, database_url=URL_OK, output_dir=None, app_env="test",
            )

    def test_connected_identity_failure_prevents_record_and_files(
        self, db, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(
            bs,
            "_verify_connected_database_identity",
            lambda url, identity: (_ for _ in ()).throw(ValueError("identity mismatch")),
        )
        with pytest.raises(ValueError, match="identity mismatch"):
            bs.create_postgres_backup(
                db,
                database_url=URL_OK,
                output_dir=str(tmp_path),
                app_env="test",
            )
        assert db.scalar(select(func.count()).select_from(BackupRecord)) == 0
        assert list(tmp_path.iterdir()) == []

    def test_missing_alembic_revision_refused_before_record(self, db, tmp_path, monkeypatch):
        monkeypatch.setattr(bs, "_current_alembic_revision", lambda url: None)
        with pytest.raises(ValueError, match="Alembic"):
            bs.create_postgres_backup(
                db,
                database_url=URL_OK,
                output_dir=str(tmp_path),
                app_env="test",
            )
        assert db.scalar(select(func.count()).select_from(BackupRecord)) == 0

    def test_failed_dump_records_failure_and_alerts(self, db, tmp_path, monkeypatch):
        from app.core.config import settings

        # pg_dump binary that does not exist -> RuntimeError -> FAILED record
        monkeypatch.setattr(settings, "backup_pg_dump_bin", "definitely-not-pg_dump-xyz")
        result = bs.create_postgres_backup(
            db, database_url=URL_OK, output_dir=str(tmp_path), app_env="test",
        )
        assert result.record.status == BackupStatus.FAILED
        assert result.dump_path is None
        assert result.record.error_summary == "RuntimeError"
        # Coupled into the Phase 2A alert contract (deduped by fingerprint).
        alerts = db.scalars(select(OperationalAlert)).all()
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.CRITICAL
        assert alerts[0].fingerprint == "backup_failed_ops_db"

    def test_manifest_and_artifacts_complete(self, db, tmp_path, monkeypatch):
        """Full happy path with a stub pg_dump writing deterministic bytes."""
        from app.core.config import settings

        stub = tmp_path / "stub_pg_dump.bat"
        stub.write_text(
            "@echo off\n"
            "setlocal enabledelayedexpansion\n"
            "set OUTFILE=\n"
            ":next\n"
            "if \"%~1\"==\"\" goto write\n"
            "if \"%~1\"==\"--file\" set OUTFILE=%~2\n"
            "shift\n"
            "goto next\n"
            ":write\n"
            "echo FAKE-DUMP-CONTENT-0123456789>!OUTFILE!\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(settings, "backup_pg_dump_bin", str(stub))
        monkeypatch.setattr(
            bs, "_current_alembic_revision", lambda url: "b7c4d1e9f2a3"
        )

        result = bs.create_postgres_backup(
            db, database_url=URL_OK, output_dir=str(tmp_path), app_env="test",
        )
        record = result.record
        assert record.status == BackupStatus.COMPLETED
        assert record.filename == f"{record.backup_key}.dump"
        assert record.size_bytes and record.size_bytes > 0
        assert len(record.checksum_sha256) == 64
        assert record.alembic_revision == "b7c4d1e9f2a3"
        assert record.completed_at is not None
        assert record.offserver_status.value == "pending"

        # All three artifacts exist with managed names.
        dump = tmp_path / f"{record.backup_key}.dump"
        sha = tmp_path / f"{record.backup_key}.sha256"
        manifest_path = tmp_path / f"{record.backup_key}.json"
        assert dump.is_file() and sha.is_file() and manifest_path.is_file()

        # Checksum file content matches the actual file hash.
        actual = bs._sha256_file(dump)
        assert sha.read_text(encoding="utf-8").split()[0] == actual
        assert record.checksum_sha256 == actual

        # Manifest is credential-free JSON with the required fields.
        import json

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for field in ("backup_key", "created_at", "database", "host", "port",
                      "user", "size_bytes", "checksum_sha256", "format", "alembic_revision"):
            assert field in manifest
        manifest_text = manifest_path.read_text(encoding="utf-8")
        assert "secret_password" not in manifest_text
        assert str(URL_OK) not in manifest_text

        # DB record identity recorded safely (no password anywhere).
        assert record.database_name == "ops_db"
        assert record.database_host == "127.0.0.1"

    def test_offserver_status_requires_upload_and_verify(self, db, tmp_path, monkeypatch):
        from app.core.config import settings

        stub = tmp_path / "stub_pg_dump.bat"
        stub.write_text(
            "@echo off\nsetlocal enabledelayedexpansion\nset OUTFILE=\n:next\n"
            "if \"%~1\"==\"\" goto write\nif \"%~1\"==\"--file\" set OUTFILE=%~2\n"
            "shift\ngoto next\n:write\necho OFFSERVER>!OUTFILE!\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(settings, "backup_pg_dump_bin", str(stub))
        provider = __import__("unittest.mock", fromlist=["Mock"]).Mock()
        provider.upload.return_value = True
        provider.verify.return_value = False

        result = bs.create_postgres_backup(
            db,
            database_url=URL_OK,
            output_dir=str(tmp_path),
            app_env="test",
            provider=provider,
        )

        assert result.record.status == BackupStatus.COMPLETED
        assert result.record.offserver_status.value == "failed"
        provider.upload.assert_called_once()
        provider.verify.assert_called_once()

    def test_verify_roundtrip_and_mismatch(self, db, tmp_path, monkeypatch):
        from app.core.config import settings

        stub = tmp_path / "stub_pg_dump.bat"
        stub.write_text(
            "@echo off\nsetlocal enabledelayedexpansion\nset OUTFILE=\n:next\n"
            "if \"%~1\"==\"\" goto write\nif \"%~1\"==\"--file\" set OUTFILE=%~2\n"
            "shift\ngoto next\n:write\necho VERIFY-ME>!OUTFILE!\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(settings, "backup_pg_dump_bin", str(stub))
        monkeypatch.setattr(bs, "_current_alembic_revision", lambda url: "b7c4d1e9f2a3")

        result = bs.create_postgres_backup(
            db, database_url=URL_OK, output_dir=str(tmp_path), app_env="test",
        )
        key = result.record.backup_key

        # Happy verify
        verified = bs.verify_postgres_backup(db, backup_key=key, output_dir=str(tmp_path))
        assert verified.verified_at is not None

        # Corrupt the dump -> checksum mismatch refuses
        dump = tmp_path / f"{key}.dump"
        dump.write_bytes(dump.read_bytes() + b"CORRUPTION")
        with pytest.raises(ValueError, match="Checksum mismatch"):
            bs.verify_postgres_backup(db, backup_key=key, output_dir=str(tmp_path))

        # Missing artifact refuses
        (tmp_path / f"{key}.json").unlink()
        dump.write_bytes(b"restored content")  # re-fix checksum won't matter
        with pytest.raises(ValueError, match="Missing artifact"):
            bs.verify_postgres_backup(db, backup_key=key, output_dir=str(tmp_path))

    def test_verify_unknown_key_refused(self, db):
        with pytest.raises(ValueError, match="not found"):
            bs.verify_postgres_backup(db, backup_key="backup-19990101-000000")

    def test_verify_non_completed_refused(self, db, tmp_path):
        record = BackupRecord(
            backup_key="backup-20260917-000001", status=BackupStatus.FAILED,
            database_name="ops_db", database_host="127.0.0.1",
            database_port=55447, database_user="ops_user",
        )
        db.add(record)
        db.commit()
        with pytest.raises(ValueError, match="not COMPLETED"):
            bs.verify_postgres_backup(db, backup_key="backup-20260917-000001", output_dir=str(tmp_path))

    def test_verify_refuses_record_filename_traversal(self, db, tmp_path):
        record = BackupRecord(
            backup_key="backup-20260917-000002",
            status=BackupStatus.COMPLETED,
            database_name="ops_db",
            database_host="127.0.0.1",
            database_port=55447,
            database_user="ops_user",
            filename="../backup-20260917-000002.dump",
        )
        db.add(record)
        db.commit()

        with pytest.raises(ValueError, match="filename mismatch"):
            bs.verify_postgres_backup(
                db,
                backup_key=record.backup_key,
                output_dir=str(tmp_path),
            )


class TestRetention:
    @staticmethod
    def _key_days_ago(days: int) -> str:
        timestamp = datetime.now(timezone.utc) - timedelta(days=days)
        return f"backup-{timestamp.strftime('%Y%m%d-%H%M%S')}"

    def _make_artifacts(self, directory: Path, keys: list[str], extra_unmanaged: bool = False):
        import hashlib
        import json

        for key in keys:
            content = b"d"
            checksum = hashlib.sha256(content).hexdigest()
            (directory / f"{key}.dump").write_bytes(content)
            (directory / f"{key}.sha256").write_text(
                f"{checksum}  {key}.dump\n"
            )
            (directory / f"{key}.json").write_text(json.dumps({
                "backup_key": key,
                "status": "completed",
                "checksum_sha256": checksum,
            }))
        if extra_unmanaged:
            (directory / "important-manual-notes.txt").write_text("keep me")
            (directory / "backup-custom-name.dump").write_text("not managed")

    def test_retention_disabled_refuses(self, tmp_path, monkeypatch):
        from app.core.config import settings

        monkeypatch.setattr(settings, "backup_retention_keep_last", 0)
        monkeypatch.setattr(settings, "backup_retention_keep_days", 0)
        with pytest.raises(ValueError, match="Retention is disabled"):
            bs.apply_retention(output_dir=str(tmp_path))

    def test_keep_last_deletes_oldest_only(self, tmp_path, monkeypatch):
        from app.core.config import settings

        keys = [f"backup-2026091{i}-120000" for i in range(1, 5)]
        self._make_artifacts(tmp_path, keys)
        monkeypatch.setattr(settings, "backup_retention_keep_last", 2)
        monkeypatch.setattr(settings, "backup_retention_keep_days", 0)
        deleted = bs.apply_retention(output_dir=str(tmp_path))
        # 2 oldest dumps x 3 artifacts each deleted
        assert len(deleted) == 6
        remaining = sorted(p.name for p in tmp_path.iterdir())
        assert f"{keys[2]}.dump" in remaining and f"{keys[3]}.dump" in remaining
        assert f"{keys[0]}.dump" not in remaining

    def test_combined_policy_deletes_only_when_all_active_rules_match(self, tmp_path):
        newest, second, young_outside, old_outside, oldest_outside = (
            self._key_days_ago(days) for days in (1, 2, 10, 40, 50)
        )
        self._make_artifacts(
            tmp_path,
            [newest, second, young_outside, old_outside, oldest_outside],
        )

        deleted = bs.apply_retention(
            output_dir=str(tmp_path), keep_last=2, keep_days=30
        )

        assert f"{young_outside}.dump" not in deleted
        assert (tmp_path / f"{young_outside}.dump").is_file()
        assert f"{old_outside}.dump" in deleted
        assert f"{oldest_outside}.dump" in deleted
        assert (tmp_path / f"{newest}.dump").is_file()
        assert (tmp_path / f"{second}.dump").is_file()

    def test_combined_policy_keeps_old_backups_that_are_in_keep_last(self, tmp_path):
        keys = [self._key_days_ago(days) for days in (40, 50, 60, 70)]
        self._make_artifacts(tmp_path, keys)

        deleted = bs.apply_retention(
            output_dir=str(tmp_path), keep_last=2, keep_days=30
        )

        assert (tmp_path / f"{keys[0]}.dump").is_file()
        assert (tmp_path / f"{keys[1]}.dump").is_file()
        assert f"{keys[2]}.dump" in deleted
        assert f"{keys[3]}.dump" in deleted

    def test_retention_uses_key_timestamp_not_filesystem_mtime(self, tmp_path):
        import os

        keys = [self._key_days_ago(days) for days in (1, 2, 3, 4)]
        self._make_artifacts(tmp_path, keys)
        ancient_mtime = (datetime.now(timezone.utc) - timedelta(days=365)).timestamp()
        fresh_mtime = datetime.now(timezone.utc).timestamp()
        os.utime(tmp_path / f"{keys[0]}.dump", (ancient_mtime, ancient_mtime))
        os.utime(tmp_path / f"{keys[-1]}.dump", (fresh_mtime, fresh_mtime))

        deleted = bs.apply_retention(
            output_dir=str(tmp_path), keep_last=2, keep_days=0
        )

        assert (tmp_path / f"{keys[0]}.dump").is_file()
        assert (tmp_path / f"{keys[1]}.dump").is_file()
        assert f"{keys[2]}.dump" in deleted
        assert f"{keys[3]}.dump" in deleted

    def test_keep_days_only_deletes_by_key_timestamp(self, tmp_path):
        recent = self._key_days_ago(10)
        old = self._key_days_ago(40)
        self._make_artifacts(tmp_path, [recent, old])

        deleted = bs.apply_retention(
            output_dir=str(tmp_path), keep_last=0, keep_days=30
        )

        assert (tmp_path / f"{recent}.dump").is_file()
        assert f"{old}.dump" in deleted

    def test_malformed_managed_looking_timestamp_is_never_deleted(self, tmp_path):
        malformed = "backup-20261340-250000"
        valid = self._key_days_ago(1)
        self._make_artifacts(tmp_path, [malformed, valid])

        deleted = bs.apply_retention(
            output_dir=str(tmp_path), keep_last=1, keep_days=0
        )

        assert deleted == []
        assert (tmp_path / f"{malformed}.dump").is_file()

    def test_unmanaged_files_never_deleted(self, tmp_path, monkeypatch):
        from app.core.config import settings

        keys = [f"backup-2026091{i}-120000" for i in range(1, 4)]
        self._make_artifacts(tmp_path, keys, extra_unmanaged=True)
        monkeypatch.setattr(settings, "backup_retention_keep_last", 1)
        monkeypatch.setattr(settings, "backup_retention_keep_days", 0)
        bs.apply_retention(output_dir=str(tmp_path))
        assert (tmp_path / "important-manual-notes.txt").is_file()
        assert (tmp_path / "backup-custom-name.dump").is_file()

    def test_managed_name_without_valid_manifest_is_never_deleted(self, tmp_path):
        keys = ["backup-20260911-120000", "backup-20260912-120000"]
        self._make_artifacts(tmp_path, keys)
        (tmp_path / f"{keys[0]}.json").write_text("{}")

        deleted = bs.apply_retention(output_dir=str(tmp_path), keep_last=1, keep_days=0)

        assert deleted == []
        assert (tmp_path / f"{keys[0]}.dump").is_file()

    def test_never_deletes_last_backup(self, tmp_path, monkeypatch):
        from app.core.config import settings

        key = self._key_days_ago(10)
        self._make_artifacts(tmp_path, [key])
        # keep_last=0 + keep_days=1 would delete it; guard preserves the final backup.
        monkeypatch.setattr(settings, "backup_retention_keep_last", 0)
        monkeypatch.setattr(settings, "backup_retention_keep_days", 1)
        deleted = bs.apply_retention(output_dir=str(tmp_path))
        assert (tmp_path / f"{key}.dump").is_file()
        assert deleted == []


class TestOffServerProvider:
    def test_upload_verify_roundtrip(self, tmp_path):
        provider = bs.FilesystemBackupProvider(tmp_path / "offserver")
        key = "backup-20260917-101500"
        data = b"OFFSERVER-CONTENT"
        checksum = __import__("hashlib").sha256(data).hexdigest()

        assert provider.upload(key=key, filename=f"{key}.dump", data=data, checksum_sha256=checksum) is True
        assert provider.verify(key=key, filename=f"{key}.dump", checksum_sha256=checksum) is True
        assert provider.verify(key=key, filename=f"{key}.dump", checksum_sha256="0" * 64) is False

    def test_upload_checksum_mismatch_cleans_up(self, tmp_path):
        provider = bs.FilesystemBackupProvider(tmp_path / "offserver")
        key = "backup-20260917-101500"
        assert provider.upload(
            key=key, filename=f"{key}.dump", data=b"x", checksum_sha256="f" * 64
        ) is False
        assert not (tmp_path / "offserver" / key / f"{key}.dump").exists()

    def test_refuses_unmanaged_keys(self, tmp_path):
        provider = bs.FilesystemBackupProvider(tmp_path)
        with pytest.raises(ValueError):
            provider.upload(key="k", filename="evil.txt", data=b"x", checksum_sha256="0" * 64)
        # Traversal via the key directory component is refused: resolving
        # ../k/backup-... escapes the provider root, so parent != root/key.
        with pytest.raises(ValueError):
            provider.upload(key="..", filename="backup-20260917-000000.dump", data=b"x", checksum_sha256="0" * 64)
        # The provider contract keys by managed backup key; a traversal
        # filename is refused by _path_for before any filesystem access.
        with pytest.raises(ValueError):
            provider.upload(key="k", filename="../backup-20260917-000000.dump", data=b"x", checksum_sha256="0" * 64)
        with pytest.raises(ValueError):
            provider.upload(
                key="backup-20260917-000000",
                filename="backup-20260917-000001.dump",
                data=b"x",
                checksum_sha256="0" * 64,
            )

    def test_delete_only_exact_managed_key(self, tmp_path):
        provider = bs.FilesystemBackupProvider(tmp_path)
        key = "backup-20260917-101500"
        provider.upload(key=key, filename=f"{key}.dump", data=b"x", checksum_sha256=__import__("hashlib").sha256(b"x").hexdigest())
        provider.upload(key="backup-20260917-101501", filename="backup-20260917-101501.dump", data=b"y", checksum_sha256=__import__("hashlib").sha256(b"y").hexdigest())
        assert provider.delete(key=key, filename=f"{key}.dump") is True
        assert not (tmp_path / key / f"{key}.dump").exists()
        assert (tmp_path / "backup-20260917-101501" / "backup-20260917-101501.dump").is_file()
        assert provider.delete(key=key, filename=f"{key}.dump") is False


# ==========================================
# OPS-006 — RESTORE TARGET VALIDATION
# ==========================================


class TestRestoreTargetValidation:
    def _validate(self, identity, **overrides):
        kwargs = dict(
            expected_host="127.0.0.1",
            expected_port=55448,
            expected_database="viralinmas_ops_restore_test",
            expected_user="viralinmas_ops_restore",
            allowed_hosts="127.0.0.1,localhost",
            forbidden_db_names="viralinmas,viralinmas_production,postgres",
            app_env="test",
        )
        kwargs.update(overrides)
        return bs.validate_restore_target(target_identity=identity, **kwargs)

    def test_valid_target_passes(self):
        identity = bs.parse_database_identity(
            "postgresql://viralinmas_ops_restore:pw@127.0.0.1:55448/viralinmas_ops_restore_test"
        )
        assert self._validate(identity) == []

    def test_production_env_refused(self):
        identity = bs.parse_database_identity(
            "postgresql://viralinmas_ops_restore:pw@127.0.0.1:55448/viralinmas_ops_restore_test"
        )
        errors = self._validate(identity, app_env="production")
        assert any("production" in e for e in errors)

    def test_forbidden_db_names_refused(self):
        identity = bs.parse_database_identity("postgresql://u:pw@127.0.0.1:55448/viralinmas")
        errors = self._validate(identity, expected_database="")
        assert any("forbidden" in e for e in errors)

    def test_prod_like_name_refused(self):
        identity = bs.parse_database_identity("postgresql://u:pw@127.0.0.1:55448/viralinmas_prod")
        errors = self._validate(identity, expected_database="")
        assert any("resembles production" in e for e in errors)

    def test_non_loopback_host_refused(self):
        identity = bs.parse_database_identity("postgresql://u:pw@10.0.0.5:55448/viralinmas_ops_restore_test")
        errors = self._validate(identity, expected_host="")
        assert any("loopback" in e for e in errors)

    def test_wrong_identity_refused(self):
        identity = bs.parse_database_identity("postgresql://other:pw@127.0.0.1:5432/other_db")
        errors = self._validate(identity)
        # port, database, user mismatch (host 127.0.0.1 matches expected)
        assert len(errors) >= 3
        assert any("port" in e for e in errors)
        assert any("database" in e for e in errors)
        assert any("user" in e for e in errors)

    def test_unallowed_host_refused(self):
        identity = bs.parse_database_identity("postgresql://u:pw@db.internal:55448/viralinmas_ops_restore_test")
        errors = self._validate(identity, expected_host="")
        assert any("not allowed" in e for e in errors)

    def test_incomplete_expected_identity_is_refused(self):
        identity = bs.parse_database_identity(
            "postgresql://u:pw@127.0.0.1:55448/restore_test"
        )
        errors = self._validate(
            identity,
            expected_host="",
            expected_port=0,
            expected_database="",
            expected_user="",
        )
        assert any("incomplete" in error for error in errors)


class TestRestoreDrillTargetUrl:
    """The drill must restore the DEDICATED target URL, never the record
    store, even when both identities would individually pass guards."""

    RECORD_STORE_URL = "postgresql://ops_user:pw@127.0.0.1:55446/viralinmas_ops_test"
    DEDICATED_TARGET_URL = "postgresql://restore_user:pw@127.0.0.1:55448/viralinmas_ops_restore_test"

    def _resolved_target(self, monkeypatch, *, drill_url):
        from app.core.config import settings

        monkeypatch.setattr(settings, "database_url", self.RECORD_STORE_URL)
        monkeypatch.setattr(settings, "restore_drill_database_url", drill_url)
        monkeypatch.setattr(settings, "restore_drill_db_host", "127.0.0.1")
        monkeypatch.setattr(settings, "restore_drill_db_port", 55448)
        monkeypatch.setattr(settings, "restore_drill_db_name", "viralinmas_ops_restore_test")
        monkeypatch.setattr(settings, "restore_drill_db_user", "restore_user")
        s = settings
        target_url = bs.restore_target_url()
        return bs.parse_database_identity(target_url)

    def test_empty_drill_url_is_refused_without_database_url_fallback(self, monkeypatch):
        with pytest.raises(ValueError, match="fallback is forbidden"):
            self._resolved_target(monkeypatch, drill_url="")

    def test_dedicated_drill_url_wins(self, monkeypatch):
        target = self._resolved_target(monkeypatch, drill_url=self.DEDICATED_TARGET_URL)
        assert target.database == "viralinmas_ops_restore_test"
        assert target.user == "restore_user"

    def test_dedicated_target_passes_its_own_guards(self, monkeypatch):
        from app.core.config import settings

        monkeypatch.setattr(settings, "database_url", self.RECORD_STORE_URL)
        monkeypatch.setattr(settings, "restore_drill_database_url", self.DEDICATED_TARGET_URL)
        target = bs.parse_database_identity(self.DEDICATED_TARGET_URL)
        errors = bs.validate_restore_target(
            target_identity=target,
            expected_host="127.0.0.1", expected_port=55448,
            expected_database="viralinmas_ops_restore_test",
            expected_user="restore_user",
            allowed_hosts="127.0.0.1,localhost",
            forbidden_db_names="viralinmas,viralinmas_production,postgres",
            app_env="test",
        )
        assert errors == []

    def test_same_server_endpoint_is_refused_even_for_different_database(self):
        source = bs.parse_database_identity(
            "postgresql://source:pw@127.0.0.1:55447/source_test"
        )
        target = bs.parse_database_identity(
            "postgresql://restore:pw@127.0.0.1:55447/restore_test"
        )
        with pytest.raises(ValueError, match="separate server endpoint"):
            bs.validate_restore_separation(source, target)

    def test_loopback_aliases_cannot_bypass_endpoint_separation(self):
        source = bs.parse_database_identity(
            "postgresql://source:pw@localhost:55447/source_test"
        )
        target = bs.parse_database_identity(
            "postgresql://restore:pw@127.0.0.1:55447/restore_test"
        )
        with pytest.raises(ValueError, match="separate server endpoint"):
            bs.validate_restore_separation(source, target)


class TestBackupRecordApiData:
    def test_to_data_excludes_paths_and_credentials(self, db):
        record = BackupRecord(
            backup_key="backup-20260917-101500",
            status=BackupStatus.COMPLETED,
            kind=bs.BackupKind.POSTGRES_CUSTOM,
            offserver_status=bs.OffServerStatus.PENDING,
            database_name="ops_db",
            database_host="127.0.0.1",
            database_port=55447,
            database_user="ops_user",
            filename="backup-20260917-101500.dump",
            size_bytes=123,
            checksum_sha256="a" * 64,
            metadata_json={"database": "ops_db"},
        )
        data = bs.backup_to_data(record)
        serialized = str(data)
        assert "C:\\" not in serialized and "/" not in serialized.replace("postgres_custom", "")
        assert "secret" not in serialized
        assert data["backup_key"] == "backup-20260917-101500"


class TestCliSafety:
    def test_create_cli_defaults_to_dry_run(self, monkeypatch, tmp_path, capsys):
        from app.core.config import settings
        from scripts import create_postgres_backup as script

        monkeypatch.setattr(settings, "database_url", URL_OK)
        monkeypatch.setattr(settings, "app_env", "test")
        monkeypatch.setattr(settings, "backup_output_dir", str(tmp_path))
        monkeypatch.setattr("sys.argv", ["create_postgres_backup.py"])

        assert script.main() == 0
        assert "DRY-RUN" in capsys.readouterr().out
        assert list(tmp_path.iterdir()) == []

    def test_restore_cli_defaults_to_dry_run_and_uses_dedicated_url(
        self, monkeypatch, capsys
    ):
        from app.core.config import settings
        from scripts import restore_postgres_backup_drill as script

        monkeypatch.setattr(
            settings,
            "database_url",
            "postgresql://ops_user:pw@127.0.0.1:55447/ops_db",
        )
        monkeypatch.setattr(
            settings,
            "restore_drill_database_url",
            "postgresql://restore_user:pw@127.0.0.1:55448/viralinmas_ops_restore_test",
        )
        monkeypatch.setattr(settings, "restore_drill_db_host", "127.0.0.1")
        monkeypatch.setattr(settings, "restore_drill_db_port", 55448)
        monkeypatch.setattr(settings, "restore_drill_db_name", "viralinmas_ops_restore_test")
        monkeypatch.setattr(settings, "restore_drill_db_user", "restore_user")
        monkeypatch.setattr(settings, "app_env", "test")
        monkeypatch.setattr(
            "sys.argv",
            ["restore_postgres_backup_drill.py", "backup-20260917-101500"],
        )

        assert script.main() == 0
        output = capsys.readouterr().out
        assert "DRY-RUN" in output
        assert "secret" not in output.lower()
