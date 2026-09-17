"""Phase 2B — PostgreSQL backup / off-server / restore-drill foundation.

Safety contract (fail-closed everywhere):

- Identity first: every dump/restore/verify verifies the parsed DATABASE_URL
  identity BEFORE any subprocess runs or any file is written.
- No credentials anywhere: manifests, records, logs and errors never carry
  passwords or connection strings. The password is passed to pg_dump /
  pg_restore via the PGPASSWORD environment of the child process only.
- Output confinement: backups are written ONLY inside the configured
  ``backup_output_dir``; filenames are generated here, never accepted from
  callers; path traversal is refused.
- Retention deletes ONLY managed artifacts (validated
  ``backup-YYYYMMDD-HHMMSS.dump/.sha256/.json`` names) inside the configured
  directory. Unmanaged files are never touched.
- Restore drill targets ONLY the exact configured disposable identity;
  production-looking names and non-loopback hosts are refused.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.operations import (
    AlertSeverity,
    BackupKind,
    BackupRecord,
    BackupStatus,
    OffServerStatus,
)


# ==========================================
# SAFE IDENTITY HELPERS
# ==========================================


@dataclass(frozen=True)
class DatabaseIdentity:
    """Parsed, credential-free database identity."""

    driver: str
    host: str
    port: int
    database: str
    user: str
    port_explicit: bool

    def safe_label(self) -> str:
        return f"{self.database}@{self.host}:{self.port}"


def parse_database_identity(database_url: str) -> DatabaseIdentity:
    """Parse DATABASE_URL into a credential-free identity.

    Raises ValueError for unparseable URLs rather than guessing.
    """
    from sqlalchemy.engine import make_url

    try:
        url = make_url(database_url)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"DATABASE_URL is not parseable: {exc.__class__.__name__}") from exc

    if not str(url.drivername or "").startswith("postgresql"):
        raise ValueError("Backup requires a PostgreSQL DATABASE_URL.")
    if not url.database:
        raise ValueError("DATABASE_URL has no database name.")
    return DatabaseIdentity(
        driver=str(url.drivername),
        host=str(url.host or ""),
        port=int(url.port or 5432),
        database=str(url.database),
        user=str(url.username or ""),
        port_explicit=url.port is not None,
    )


def _sync_dsn(database_url: str) -> str:
    """Strip SQLAlchemy driver suffixes for libpq-facing consumers.

    ``postgresql+psycopg://`` works for SQLAlchemy's psycopg3 dialect but
    NOT for pg_dump/pg_restore argv or a plain ``create_engine`` without
    the driver installed. Plain ``postgresql://`` is understood by libpq
    (CLI tools) and resolves to the installed psycopg3 dialect when the
    repo's SQLAlchemy is configured for it. But plain create_engine maps
    'postgresql://' to psycopg2, so Python-side connections must keep the
    original driver: use _sync_dsn ONLY for CLI subprocess URLs, and
    _sync_engine_url for Python engines.
    """
    return re.sub(r"^postgresql\+psycopg\d*\b", "postgresql", database_url)


def _libpq_dsn_without_password(database_url: str) -> str:
    """Return a libpq DSN safe for process argv (password is env-only)."""
    from sqlalchemy.engine import make_url

    url = make_url(_sync_dsn(database_url))._replace(password=None)
    return url.render_as_string(hide_password=False)


def _sync_engine_url(database_url: str) -> str:
    """URL for Python-side engines: force the repo-standard psycopg3
    dialect, keeping credentials untouched. Plain ``postgresql://`` would
    resolve to psycopg2 (not installed here)."""
    url = re.sub(r"^postgresql\+psycopg\d*\b", "postgresql+psycopg", database_url)
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


# ==========================================
# OUTPUT PATH SAFETY
# ==========================================

MANAGED_DUMP_RE = re.compile(
    r"^backup-\d{8}-\d{6}\.(dump|sha256|json)$"
)
MANAGED_KEY_RE = re.compile(r"^backup-\d{8}-\d{6}$")
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def _is_inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def backup_dir(output_dir: str | Path | None = None) -> Path:
    """Resolve a safe backup directory outside the repository."""
    raw = settings.backup_output_dir if output_dir is None else output_dir
    if not raw or not str(raw).strip():
        raise ValueError(
            "BACKUP_OUTPUT_DIR is not configured; refusing to guess a "
            "backup location (default is fail-closed)."
        )
    path = Path(str(raw).strip()).resolve()
    if path == Path(path.anchor):
        raise ValueError("Backup directory must not be a filesystem root.")
    if _is_inside(path, REPOSITORY_ROOT):
        raise ValueError("Backup directory must be outside the Git repository.")
    return path


def safe_backup_path(filename: str, *, output_dir: str | Path | None = None) -> Path:
    """Resolve a managed filename inside the backup dir; refuse anything else.

    Path traversal, absolute paths, subdirectories and unmanaged names are
    all rejected. Only ``backup-YYYYMMDD-HHMMSS.{dump,sha256,json}`` are
    considered managed artifacts of this system.
    """
    if os.path.isabs(filename) or "/" in filename or "\\" in filename:
        raise ValueError(f"Refusing non-relative filename: {filename!r}")
    if filename in {".", ".."} or not MANAGED_DUMP_RE.match(filename):
        raise ValueError(f"Refusing unmanaged backup filename: {filename!r}")
    directory = backup_dir(output_dir)
    resolved = (directory / filename).resolve()
    if resolved.parent != directory:
        raise ValueError("Path traversal detected in backup filename.")
    return resolved


def new_backup_key(now: datetime) -> str:
    """backup-YYYYMMDD-HHMMSS base key shared by the three artifacts."""
    return f"backup-{now.strftime('%Y%m%d-%H%M%S')}"


# ==========================================
# SUBPROCESS EXECUTION (no secrets in argv)
# ==========================================


def _run_tool(
    argv: list[str],
    *,
    database_url: str,
    timeout_seconds: int = 600,
) -> subprocess.CompletedProcess:
    """Run pg_dump/pg_restore with the password confined to the child env.

    The DSN is passed via argv (pg tools require it) but the URL is never
    logged; on failure the exception carries only the tool name and exit
    code, never stderr credentials.

    Container mode: when the configured binary is a ``docker:CONTAINER``
    URI, the tool is executed INSIDE that container (``docker exec``) so
    the pg tool major version always matches the server it talks to. A
    newer client (e.g. 17) against an older server (16) emits SET commands
    the server rejects (transaction_timeout). The DSN's host:port is
    rewritten to the container-internal 'db:5432'-style coordinates only
    in container mode by the caller passing a container-resolved DSN.
    """
    binary = argv[0]
    env = dict(os.environ)
    env.pop("PGPASSWORD", None)

    if binary.startswith("docker:"):
        # Format: docker:CONTAINER:TOOL (e.g. docker:pg-ops:pg_dump).
        container, tool = binary[len("docker:"):].split(":", 1)
        url = _libpq_dsn_without_password(database_url)
        password = _extract_password(database_url)
        if password:
            env["PGPASSWORD"] = password
        # The tool runs inside the container: rewrite any host --file path
        # to a container-internal /tmp path and copy the artifact out after.
        host_file = None
        container_file = None
        inner_argv = list(argv[1:])
        for idx, part in enumerate(inner_argv):
            if part == "--file" and idx + 1 < len(inner_argv):
                host_file = Path(inner_argv[idx + 1])
                container_file = f"/tmp/{host_file.name}"
                inner_argv[idx + 1] = container_file
                break
        docker_argv = [
            "docker", "exec",
            "-e", "PGPASSWORD",
            container,
            tool,
            *inner_argv,
            "--dbname", _container_dsn(url),
        ]
        try:
            completed = subprocess.run(
                docker_argv,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                env=env,
            )
            checked = _check(completed, tool=f"docker:{container}:{tool}")
            if host_file is not None and container_file is not None:
                copy_out = subprocess.run(
                    ["docker", "cp", f"{container}:{container_file}", str(host_file)],
                    capture_output=True, text=True, timeout=300, env=env,
                )
                if copy_out.returncode != 0:
                    raise RuntimeError(
                        f"docker cp out failed with exit code {copy_out.returncode}"
                    )
            return checked
        except FileNotFoundError as exc:
            raise RuntimeError("Docker executable not found.") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"docker:{container}:{tool} timed out after {timeout_seconds}s"
            ) from exc
        finally:
            if container_file is not None:
                try:
                    subprocess.run(
                        ["docker", "exec", container, "rm", "-f", container_file],
                        capture_output=True, timeout=60,
                    )
                except (OSError, subprocess.SubprocessError):
                    pass

    url = _libpq_dsn_without_password(database_url)
    password = _extract_password(database_url)
    if password:
        env["PGPASSWORD"] = password

    try:
        completed = subprocess.run(
            argv + ["--dbname", url],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=env,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"PostgreSQL tool not found: {argv[0]}"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"{argv[0]} timed out after {timeout_seconds}s"
        ) from exc

    return _check(completed, tool=argv[0])


def _check(completed: subprocess.CompletedProcess, *, tool: str) -> subprocess.CompletedProcess:
    if completed.returncode != 0:
        # Tool stderr is intentionally not propagated: client errors may echo
        # a DSN supplied by an operator. The bounded exit code is sufficient
        # for the persistent record; detailed diagnosis stays in the local
        # tool execution context.
        raise RuntimeError(f"{tool} failed with exit code {completed.returncode}")
    return completed


def _container_dsn(url: str) -> str:
    """Rewrite a loopback DSN to container-internal coordinates.

    Inside the PostgreSQL container the server listens on localhost:5432.
    The host-mapped port is meaningless there. The database/user/password
    are preserved verbatim.
    """
    from sqlalchemy.engine import make_url

    parsed = make_url(url)
    return parsed._replace(
        host="127.0.0.1", port=5432, password=None
    ).render_as_string(hide_password=False)


def _extract_password(database_url: str) -> str:
    from sqlalchemy.engine import make_url

    try:
        url = make_url(database_url)
    except Exception:  # noqa: BLE001
        return ""
    return url.password or ""


NON_PRODUCTION_ENVS = frozenset({"development", "test", "staging"})
DISPOSABLE_NAME_MARKERS = ("test", "restore", "drill", "disposable")


def _configured_identity_errors(
    *,
    identity: DatabaseIdentity,
    expected_host: str,
    expected_port: int,
    expected_database: str,
    expected_user: str,
) -> list[str]:
    errors: list[str] = []
    if not identity.port_explicit:
        errors.append("Database URL must state its port explicitly.")
    if not identity.host or not identity.user:
        errors.append("Database URL must state host and user explicitly.")
    if not expected_host or expected_port <= 0 or not expected_database or not expected_user:
        errors.append("Expected database identity is incomplete.")
        return errors
    if identity.host != expected_host:
        errors.append(f"Database host {identity.host} != expected {expected_host}.")
    if identity.port != expected_port:
        errors.append(f"Database port {identity.port} != expected {expected_port}.")
    if identity.database != expected_database:
        errors.append(f"Database name {identity.database} != expected {expected_database}.")
    if identity.user != expected_user:
        errors.append(f"Database user {identity.user} != expected {expected_user}.")
    return errors


def validate_backup_source(
    *,
    source_identity: DatabaseIdentity,
    expected_host: str,
    expected_port: int,
    expected_database: str,
    expected_user: str,
    allowed_hosts: str,
    forbidden_db_names: str,
    app_env: str | None,
) -> list[str]:
    """Validate the declared backup source before any DB/file side effect."""
    errors = _configured_identity_errors(
        identity=source_identity,
        expected_host=expected_host,
        expected_port=expected_port,
        expected_database=expected_database,
        expected_user=expected_user,
    )
    if app_env not in NON_PRODUCTION_ENVS:
        errors.append("Backup requires an explicit non-production APP_ENV.")

    allowed = {item.strip().lower() for item in allowed_hosts.split(",") if item.strip()}
    if not allowed:
        errors.append("Backup source host allowlist is empty.")
    elif source_identity.host.lower() not in allowed:
        errors.append(f"Backup source host {source_identity.host} is not allowed.")

    forbidden = {item.strip().lower() for item in forbidden_db_names.split(",") if item.strip()}
    lowered = source_identity.database.lower()
    if lowered in forbidden or "prod" in lowered or "production" in lowered:
        errors.append(f"Backup source database {source_identity.database} is forbidden.")
    return errors


def _verify_connected_database_identity(
    database_url: str,
    expected: DatabaseIdentity,
) -> str:
    """Verify database/user and safe server address through a real connection."""
    from sqlalchemy import create_engine

    engine = create_engine(_sync_engine_url(database_url))
    try:
        with engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT current_database(), current_user, "
                    "inet_server_addr()::text, inet_server_port()"
                )
            ).one()
    finally:
        engine.dispose()

    database, user, server_address, _server_port = row
    if database != expected.database or user != expected.user:
        raise ValueError("Connected database identity does not match the declared identity.")
    if not server_address:
        raise ValueError("Connected PostgreSQL server address is unavailable.")
    try:
        address = (
            ipaddress.ip_interface(server_address).ip
            if "/" in server_address
            else ipaddress.ip_address(server_address)
        )
    except ValueError as exc:
        raise ValueError("Connected PostgreSQL server address is invalid.") from exc
    if not (address.is_loopback or address.is_private):
        raise ValueError("Connected PostgreSQL server is not local/private.")
    return str(address)


def _backup_row_counts(database_url: str) -> dict[str, int]:
    """Safe aggregate invariants stored in the manifest (never row data)."""
    from sqlalchemy import create_engine

    engine = create_engine(_sync_engine_url(database_url))
    try:
        with engine.connect() as connection:
            return {
                "admin_users": int(connection.execute(text("SELECT count(*) FROM admin_users")).scalar()),
                "operational_alerts": int(connection.execute(text("SELECT count(*) FROM operational_alerts")).scalar()),
            }
    finally:
        engine.dispose()


# ==========================================
# BACKUP (OPS-004)
# ==========================================


@dataclass
class BackupResult:
    record: BackupRecord
    dump_path: Path | None


def create_postgres_backup(
    db: Session,
    *,
    database_url: str | None = None,
    output_dir: str | None = None,
    app_env: str | None = None,
    provider: "OffServerBackupProvider | None" = None,
) -> BackupResult:
    """Create one pg_dump custom-format backup with checksum + manifest.

    Fail-closed: refuses unset output dir, refuses to run when APP_ENV is
    production without an explicit dedicated backup identity, records a
    FAILED BackupRecord on any dump/verify error.
    """
    from app.core.config import settings as s

    resolved_url = database_url if database_url is not None else s.database_url
    resolved_env = app_env if app_env is not None else s.app_env

    identity = parse_database_identity(resolved_url)
    identity_errors = validate_backup_source(
        source_identity=identity,
        expected_host=s.backup_source_db_host,
        expected_port=s.backup_source_db_port,
        expected_database=s.backup_source_db_name,
        expected_user=s.backup_source_db_user,
        allowed_hosts=s.backup_source_allowed_hosts,
        forbidden_db_names=s.backup_forbidden_db_names,
        app_env=resolved_env,
    )
    if identity_errors:
        raise ValueError("Backup source refused: " + "; ".join(identity_errors))

    directory = backup_dir(output_dir)
    connected_address = _verify_connected_database_identity(resolved_url, identity)
    alembic_rev = _current_alembic_revision(resolved_url)
    if not alembic_rev:
        raise ValueError("Backup source has no Alembic revision.")
    row_counts = _backup_row_counts(resolved_url)

    now = datetime.now(timezone.utc)
    key = new_backup_key(now)
    dump_name = f"{key}.dump"
    dump_path = safe_backup_path(dump_name, output_dir=directory)
    sha_path = safe_backup_path(f"{key}.sha256", output_dir=directory)
    manifest_path = safe_backup_path(f"{key}.json", output_dir=directory)
    if any(path.exists() for path in (dump_path, sha_path, manifest_path)):
        raise ValueError(f"Managed backup artifacts already exist for {key}.")
    if db.scalar(select(BackupRecord).where(BackupRecord.backup_key == key)) is not None:
        raise ValueError(f"BackupRecord already exists for {key}.")

    server_address = ipaddress.ip_address(connected_address)
    server_category = "loopback" if server_address.is_loopback else "private"

    record = BackupRecord(
        backup_key=key,
        kind=BackupKind.POSTGRES_CUSTOM,
        status=BackupStatus.RUNNING,
        database_name=identity.database,
        database_host=identity.host,
        database_port=identity.port,
        database_user=identity.user,
        format="custom",
        created_at=now,
        metadata_json={"source_server_category": server_category},
    )
    db.add(record)
    db.commit()

    try:
        directory.mkdir(parents=True, exist_ok=True)

        pg_dump = s.backup_pg_dump_bin
        _run_tool(
            [pg_dump, "--format=custom", "--no-password", "--file", str(dump_path)],
            database_url=resolved_url,
        )

        checksum = _sha256_file(dump_path)
        if dump_path.stat().st_size <= 0:
            raise RuntimeError("pg_dump produced an empty artifact")
        sha_path.write_text(f"{checksum}  {dump_name}\n", encoding="utf-8")

        completed_at = datetime.now(timezone.utc)
        manifest = {
            "backup_key": key,
            "kind": BackupKind.POSTGRES_CUSTOM.value,
            "status": BackupStatus.COMPLETED.value,
            "created_at": now.isoformat(),
            "completed_at": completed_at.isoformat(),
            "database": identity.database,
            "host": identity.host,
            "port": identity.port,
            "user": identity.user,
            "size_bytes": dump_path.stat().st_size,
            "checksum_sha256": checksum,
            "format": "custom",
            "alembic_revision": alembic_rev,
            "row_counts": row_counts,
            "source_server_category": server_category,
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
        )

        record.status = BackupStatus.COMPLETED
        record.filename = dump_name
        record.size_bytes = manifest["size_bytes"]
        record.checksum_sha256 = checksum
        record.alembic_revision = alembic_rev
        record.completed_at = completed_at
        record.metadata_json = manifest
        db.commit()

        if provider is not None:
            try:
                uploaded = provider.upload(
                    key=key,
                    filename=dump_name,
                    data=dump_path.read_bytes(),
                    checksum_sha256=checksum,
                )
                ok = uploaded and provider.verify(
                    key=key,
                    filename=dump_name,
                    checksum_sha256=checksum,
                )
                record.offserver_status = (
                    OffServerStatus.UPLOADED if ok else OffServerStatus.FAILED
                )
                if ok:
                    record.offserver_key = key
            except Exception as exc:  # noqa: BLE001
                record.offserver_status = OffServerStatus.FAILED
                record.error_summary = f"offserver: {exc.__class__.__name__}"
            db.commit()

        return BackupResult(record=record, dump_path=dump_path)

    except Exception as exc:  # noqa: BLE001
        for artifact in (dump_path, sha_path, manifest_path):
            if artifact.is_file():
                artifact.unlink()
        record.status = BackupStatus.FAILED
        record.error_summary = f"{exc.__class__.__name__}"
        db.commit()
        _report_backup_failure(db, record)
        return BackupResult(record=record, dump_path=None)


def _current_alembic_revision(database_url: str) -> str | None:
    try:
        from sqlalchemy import create_engine

        engine = create_engine(_sync_engine_url(database_url))
        try:
            with engine.connect() as conn:
                return conn.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar()
        finally:
            engine.dispose()
    except Exception:  # noqa: BLE001
        return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _report_backup_failure(db: Session, record: BackupRecord) -> None:
    """Couple a failed backup into the Phase 2A alert contract."""
    from app.services.operations_service import trigger_alert

    try:
        trigger_alert(
            db,
            source="backup",
            title=f"Backup gagal: {record.backup_key}",
            severity=AlertSeverity.CRITICAL,
            fingerprint=f"backup_failed_{record.database_name}",
            message=f"Backup {record.backup_key} gagal ({record.error_summary}).",
        )
    except Exception:  # noqa: BLE001
        pass  # alert coupling must never mask the original failure


def verify_postgres_backup(
    db: Session,
    *,
    backup_key: str,
    output_dir: str | None = None,
) -> BackupRecord:
    """Re-verify checksum + manifest consistency for one managed backup.

    Marks verified_at on success; raises ValueError on any mismatch.
    """
    if not MANAGED_KEY_RE.fullmatch(backup_key):
        raise ValueError(f"Refusing unmanaged backup key: {backup_key!r}")
    record = db.scalar(select(BackupRecord).where(BackupRecord.backup_key == backup_key))
    if record is None:
        raise ValueError(f"BackupRecord {backup_key} not found.")
    if record.status != BackupStatus.COMPLETED:
        raise ValueError(f"Backup {backup_key} is not COMPLETED.")

    expected_filename = f"{record.backup_key}.dump"
    if record.filename != expected_filename:
        raise ValueError(f"BackupRecord filename mismatch for {record.backup_key}")
    directory = backup_dir(output_dir)
    dump_path = safe_backup_path(record.filename, output_dir=directory)
    sha_path = safe_backup_path(f"{record.backup_key}.sha256", output_dir=directory)
    manifest_path = safe_backup_path(f"{record.backup_key}.json", output_dir=directory)

    for path in (dump_path, sha_path, manifest_path):
        if not path.is_file():
            raise ValueError(f"Missing artifact: {path.name}")

    actual = _sha256_file(dump_path)
    checksum_parts = sha_path.read_text(encoding="utf-8").split()
    if len(checksum_parts) != 2 or checksum_parts[1] != record.filename:
        raise ValueError(f"Invalid checksum manifest for {record.backup_key}")
    expected = checksum_parts[0]
    if actual != expected:
        raise ValueError(
            f"Checksum mismatch for {record.filename}: manifest {expected} != actual {actual}"
        )
    if record.checksum_sha256 and record.checksum_sha256 != actual:
        raise ValueError(f"Checksum mismatch vs BackupRecord for {record.filename}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("backup_key") != record.backup_key:
        raise ValueError(f"Manifest key mismatch for {record.backup_key}")
    if manifest.get("status") != BackupStatus.COMPLETED.value:
        raise ValueError(f"Manifest status mismatch for {record.backup_key}")
    if manifest.get("checksum_sha256") != actual:
        raise ValueError(f"Manifest checksum mismatch for {record.backup_key}")
    if manifest.get("database") != record.database_name:
        raise ValueError(f"Manifest database mismatch for {record.backup_key}")

    record.verified_at = datetime.now(timezone.utc)
    db.commit()
    return record


# ==========================================
# RETENTION
# ==========================================


def backup_timestamp_from_key(key: str) -> datetime | None:
    """Parse UTC timestamp from a managed backup key.

    Expected format: backup-YYYYMMDD-HHMMSS
    Returns timezone-aware UTC datetime or None if key is invalid.
    """
    if not MANAGED_KEY_RE.fullmatch(key):
        return None
    try:
        return datetime.strptime(
            key[len("backup-"):], "%Y%m%d-%H%M%S"
        ).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _managed_backup_dumps(directory: Path) -> list[Path]:
    """Return only complete artifact triplets with a self-identifying manifest."""
    managed: list[Path] = []
    for dump in directory.iterdir():
        if not dump.is_file() or dump.suffix != ".dump" or not MANAGED_DUMP_RE.fullmatch(dump.name):
            continue
        key = dump.stem
        if backup_timestamp_from_key(key) is None:
            # A regex-shaped but impossible date/time is not a managed
            # retention candidate. Leave every artifact untouched.
            continue
        sha_path = directory / f"{key}.sha256"
        manifest_path = directory / f"{key}.json"
        if not sha_path.is_file() or not manifest_path.is_file():
            continue
        try:
            checksum_parts = sha_path.read_text(encoding="utf-8").split()
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        checksum = manifest.get("checksum_sha256")
        if (
            manifest.get("backup_key") != key
            or manifest.get("status") != BackupStatus.COMPLETED.value
            or not isinstance(checksum, str)
            or not re.fullmatch(r"[0-9a-f]{64}", checksum)
            or checksum_parts != [checksum, dump.name]
        ):
            continue
        managed.append(dump)
    return managed


def apply_retention(
    *,
    output_dir: str | None = None,
    keep_last: int | None = None,
    keep_days: int | None = None,
) -> list[str]:
    """Delete oldest managed artifacts beyond the retention window.

    Fail-closed: only files matching the managed name pattern inside the
    configured directory are ever considered; unmanaged files are ignored
    (never deleted); refuse to delete everything when keep limits are
    unset/zero.

    Retention contract (fail-closed intersection):
    - If both keep_last and keep_days are active, a backup is deleted ONLY
      if it is outside the N newest backups AND its age exceeds D days.
    - If only keep_last is active, delete backups outside the N newest.
    - If only keep_days is active, delete backups older than D days.
    - Never delete the last valid backup.
    - Invalid/malformed keys are never deleted (fail-closed).
    """
    from app.core.config import settings as s

    keep_last = keep_last if keep_last is not None else s.backup_retention_keep_last
    keep_days = keep_days if keep_days is not None else s.backup_retention_keep_days
    if keep_last <= 0 and keep_days <= 0:
        raise ValueError(
            "Retention is disabled (both keep_last and keep_days <= 0); "
            "refusing to delete anything."
        )

    directory = backup_dir(output_dir)
    if not directory.exists():
        return []
    dumps = _managed_backup_dumps(directory)
    if not dumps:
        return []

    # Sort by canonical backup key timestamp (newest first)
    def _sort_key(dump: Path) -> datetime:
        ts = backup_timestamp_from_key(dump.stem)
        # _managed_backup_dumps already excluded invalid timestamps. Keep a
        # fail-closed fallback if this helper is ever called independently.
        return ts if ts is not None else datetime.max.replace(tzinfo=timezone.utc)

    dumps_sorted = sorted(dumps, key=_sort_key, reverse=True)
    now = datetime.now(timezone.utc)

    # Determine candidates for each active policy
    candidates_last: set[Path] = set()
    candidates_days: set[Path] = set()

    if keep_last > 0 and len(dumps_sorted) > keep_last:
        candidates_last.update(dumps_sorted[keep_last:])

    if keep_days > 0:
        cutoff = now.timestamp() - keep_days * 86400
        for dump in dumps_sorted:
            ts = backup_timestamp_from_key(dump.stem)
            if ts is not None and ts.timestamp() < cutoff:
                candidates_days.add(dump)

    # INTERSECTION: delete only if backup matches ALL active policies
    if keep_last > 0 and keep_days > 0:
        deletable = candidates_last & candidates_days
    elif keep_last > 0:
        deletable = candidates_last
    else:
        deletable = candidates_days

    # Never delete ALL dumps: keep at least one (the newest valid)
    # Find the newest valid backup (with valid timestamp)
    newest_valid = None
    for dump in dumps_sorted:
        if backup_timestamp_from_key(dump.stem) is not None:
            newest_valid = dump
            break
    if newest_valid is not None:
        deletable.discard(newest_valid)

    deleted: list[str] = []
    for dump in sorted(deletable, key=_sort_key):
        key = dump.stem
        for suffix in (".dump", ".sha256", ".json"):
            artifact = directory / f"{key}{suffix}"
            if artifact.is_file() and MANAGED_DUMP_RE.match(artifact.name):
                artifact.unlink()
                deleted.append(artifact.name)
    return deleted


# ==========================================
# OFF-SERVER PROVIDER ABSTRACTION (OPS-005)
# ==========================================


class OffServerBackupProvider(Protocol):
    """Provider contract for off-server backup storage.

    Implementations must be fail-closed: upload returns True only after the
    remote artifact is proven (re-read checksum), and delete removes only
    the exact managed key it is given.
    """

    def upload(
        self, *, key: str, filename: str, data: bytes, checksum_sha256: str
    ) -> bool: ...

    def verify(self, *, key: str, filename: str, checksum_sha256: str) -> bool: ...

    def delete(self, *, key: str, filename: str) -> bool: ...


class FilesystemBackupProvider:
    """Filesystem-backed provider for local/automated proof.

    Root is created on demand; upload re-reads the stored bytes and compares
    the SHA256 before claiming success. delete() refuses keys that do not
    match the managed pattern.
    """

    OFFSERVER_KEY_RE = re.compile(r"^backup-\d{8}-\d{6}$")

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        if self.root == Path(self.root.anchor):
            raise ValueError("Off-server provider root must not be a filesystem root.")

    def _path_for(self, key: str, filename: str) -> Path:
        # Validate the KEY strictly too: root/../backup-... resolves back to
        # root, so the parent check alone cannot catch traversal via key.
        if not self.OFFSERVER_KEY_RE.match(key):
            raise ValueError(f"Refusing unmanaged off-server key: {key!r}")
        if (
            not MANAGED_DUMP_RE.fullmatch(filename)
            or Path(filename).stem != key
            or "/" in filename
            or "\\" in filename
        ):
            raise ValueError(f"Refusing unmanaged off-server key: {key}/{filename}")
        resolved = (self.root / key / filename).resolve()
        if resolved.parent != (self.root / key).resolve():
            raise ValueError("Path traversal detected in off-server key.")
        return resolved

    def upload(
        self, *, key: str, filename: str, data: bytes, checksum_sha256: str
    ) -> bool:
        target = self._path_for(key, filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != checksum_sha256:
            target.unlink(missing_ok=True)
            return False
        return True

    def verify(self, *, key: str, filename: str, checksum_sha256: str) -> bool:
        target = self._path_for(key, filename)
        if not target.is_file():
            return False
        return hashlib.sha256(target.read_bytes()).hexdigest() == checksum_sha256

    def delete(self, *, key: str, filename: str) -> bool:
        target = self._path_for(key, filename)
        if target.is_file():
            target.unlink()
            return True
        return False


# ==========================================
# RESTORE DRILL (OPS-006)
# ==========================================


@dataclass
class RestoreDrillResult:
    ok: bool
    invariants: dict[str, bool]
    failures: list[str]
    alembic_revision: str | None


RESTORE_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def validate_restore_target(
    *,
    target_identity: DatabaseIdentity,
    expected_host: str,
    expected_port: int,
    expected_database: str,
    expected_user: str,
    allowed_hosts: str,
    forbidden_db_names: str,
    app_env: str | None = None,
) -> list[str]:
    """Every violated restore-target invariant; empty list = safe target."""
    errors = _configured_identity_errors(
        identity=target_identity,
        expected_host=expected_host,
        expected_port=expected_port,
        expected_database=expected_database,
        expected_user=expected_user,
    )

    if app_env != "test":
        errors.append(
            "APP_ENV=production is forbidden; restore drill requires APP_ENV=test."
            if app_env == "production"
            else "Restore drill requires APP_ENV=test."
        )

    allowed = {h.strip().lower() for h in allowed_hosts.split(",") if h.strip()}
    if target_identity.host.lower() not in allowed:
        errors.append(f"Restore target host {target_identity.host} is not allowed.")
    if target_identity.host.lower() not in RESTORE_LOOPBACK_HOSTS:
        errors.append("Restore target must be loopback.")

    forbidden = {n.strip().lower() for n in forbidden_db_names.split(",") if n.strip()}
    if target_identity.database.lower() in forbidden:
        errors.append(f"Restore target database {target_identity.database} is forbidden.")

    lowered = target_identity.database.lower()
    if "prod" in lowered:
        errors.append("Restore target database name resembles production.")
    if not any(marker in lowered for marker in DISPOSABLE_NAME_MARKERS):
        errors.append("Restore target database name is not explicitly disposable/test.")

    return errors


def restore_target_url(explicit_url: str | None = None) -> str:
    """Resolve the dedicated restore URL; DATABASE_URL fallback is forbidden."""
    value = explicit_url if explicit_url is not None else settings.restore_drill_database_url
    if not value or not str(value).strip():
        raise ValueError("RESTORE_DRILL_DATABASE_URL is required; DATABASE_URL fallback is forbidden.")
    return str(value)


def validate_restore_separation(
    source: DatabaseIdentity,
    target: DatabaseIdentity,
) -> None:
    def canonical_endpoint(identity: DatabaseIdentity) -> tuple[str, int]:
        host = identity.host.strip().lower()
        if host in RESTORE_LOOPBACK_HOSTS:
            host = "loopback"
        return host, identity.port

    if canonical_endpoint(source) == canonical_endpoint(target):
        raise ValueError(
            "Restore target must use a separate server endpoint from "
            "DATABASE_URL record/source DB."
        )


def run_restore_drill(
    db: Session,
    *,
    backup_key: str,
    target_database_url: str | None = None,
    output_dir: str | None = None,
    app_env: str | None = None,
) -> RestoreDrillResult:
    """Controlled restore drill against the configured disposable target.

    Steps: verify checksum -> validate target identity -> reset ONLY the
    approved disposable DB -> pg_restore -> verify exit + alembic revision +
    ORM smoke -> mark BackupRecord.restore_tested_at. Never touches a
    non-approved target.
    """
    # NOTE: read the MODULE-LEVEL ``settings`` binding (not a fresh import)
    # so callers can swap ``backup_service.settings`` for a drill override.
    from sqlalchemy import create_engine

    s = settings
    resolved_env = app_env if app_env is not None else s.app_env
    target_url = restore_target_url(target_database_url)

    target = parse_database_identity(target_url)
    errors = validate_restore_target(
        target_identity=target,
        expected_host=s.restore_drill_db_host,
        expected_port=s.restore_drill_db_port,
        expected_database=s.restore_drill_db_name,
        expected_user=s.restore_drill_db_user,
        allowed_hosts=s.restore_drill_allowed_hosts,
        forbidden_db_names=s.restore_forbidden_db_names,
        app_env=resolved_env,
    )
    if errors:
        raise ValueError("Restore target refused: " + "; ".join(errors))

    source = parse_database_identity(s.database_url)
    validate_restore_separation(source, target)

    # 1) checksum of the source backup
    verify_postgres_backup(db, backup_key=backup_key, output_dir=output_dir)
    record = db.scalar(select(BackupRecord).where(BackupRecord.backup_key == backup_key))
    directory = backup_dir(output_dir)
    dump_path = safe_backup_path(record.filename, output_dir=directory)

    # Independent connected identity proof occurs before destructive DDL.
    _verify_connected_database_identity(target_url, target)

    # 2) reset ONLY the approved disposable DB (drop/recreate schema)
    engine = create_engine(_sync_engine_url(target_url))
    try:
        with engine.begin() as conn:
            conn.execute(text(
                "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
            ))
    finally:
        engine.dispose()

    # 3) restore (pg_restore with the dump file)
    pg_restore = s.backup_pg_restore_bin
    return _finish_restore_drill(
        db=db,
        record=record,
        dump_path=dump_path,
        target_url=target_url,
        target=target,
        pg_restore=pg_restore,
    )


def _pg_restore_dump(
    *,
    pg_restore: str,
    target_url: str,
    target: DatabaseIdentity,
    dump_path: Path,
) -> tuple[int, str]:
    """Run pg_restore with the dump file; returns (exit_code, first_error_line).

    Container mode (``docker:CONTAINER``): the dump is copied into the
    container's /tmp first so pg_restore inside the container can read it.
    """
    env = dict(os.environ)
    env.pop("PGPASSWORD", None)
    password = _extract_password(target_url)

    if pg_restore.startswith("docker:"):
        container = pg_restore[len("docker:"):]
        container_dump = f"/tmp/{dump_path.name}"
        try:
            copy = subprocess.run(
                ["docker", "cp", str(dump_path), f"{container}:{container_dump}"],
                capture_output=True, text=True, timeout=300, env=env,
            )
            if copy.returncode != 0:
                return copy.returncode, f"docker cp exit {copy.returncode}"
            if password:
                env["PGPASSWORD"] = password
            dsn = _container_dsn(_libpq_dsn_without_password(target_url))
            completed = subprocess.run(
                ["docker", "exec",
                 "-e", "PGPASSWORD",
                 container,
                 "pg_restore", "--no-owner", "--role", target.user,
                 "--exit-on-error", "--dbname", dsn, container_dump],
                capture_output=True, text=True, timeout=900, env=env,
            )
        except FileNotFoundError:
            return 1, "docker executable not found"
        except subprocess.TimeoutExpired:
            return 1, "docker restore timed out"
        finally:
            try:
                subprocess.run(
                    ["docker", "exec", container, "rm", "-f", container_dump],
                    capture_output=True, timeout=60,
                )
            except (OSError, subprocess.SubprocessError):
                pass
    else:
        url = _libpq_dsn_without_password(target_url)
        if password:
            env["PGPASSWORD"] = password
        try:
            completed = subprocess.run(
                [pg_restore, "--no-owner", "--role", target.user, "--exit-on-error",
                 "--dbname", url, str(dump_path)],
                capture_output=True, text=True, timeout=900, env=env,
            )
        except FileNotFoundError:
            return 1, "pg_restore executable not found"
        except subprocess.TimeoutExpired:
            return 1, "pg_restore timed out"

    if completed.returncode != 0:
        return completed.returncode, f"exit {completed.returncode}"
    return 0, ""


def _finish_restore_drill(
    *,
    db: Session,
    record: BackupRecord,
    dump_path: Path,
    target_url: str,
    target: DatabaseIdentity,
    pg_restore: str,
) -> RestoreDrillResult:
    from sqlalchemy import create_engine

    failures: list[str] = []
    invariants: dict[str, bool] = {}

    restore_rc, restore_detail = _pg_restore_dump(
        pg_restore=pg_restore, target_url=target_url,
        target=target, dump_path=dump_path,
    )
    invariants["restore_exit_success"] = restore_rc == 0
    if restore_rc != 0:
        failures.append(f"pg_restore failed: {restore_detail}")

    engine = create_engine(_sync_engine_url(target_url))
    revision = None
    try:
        with engine.connect() as conn:
            revision = conn.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar()
            invariants["alembic_revision_present"] = revision is not None
            if revision and record.alembic_revision and revision != record.alembic_revision:
                failures.append(
                    f"Alembic revision {revision} != backup revision {record.alembic_revision}"
                )
            # ORM smoke: core tables readable with expected shape
            users_count = conn.execute(text("SELECT count(*) FROM admin_users")).scalar()
            invariants["admin_users_readable"] = users_count is not None and users_count >= 0
            ops_count = conn.execute(
                text("SELECT count(*) FROM operational_alerts")
            ).scalar()
            invariants["operations_tables_present"] = ops_count is not None
            expected_counts = (record.metadata_json or {}).get("row_counts", {})
            for table_name in ("admin_users", "operational_alerts"):
                if table_name in expected_counts:
                    actual_count = int(
                        conn.execute(text(f"SELECT count(*) FROM {table_name}")).scalar()
                    )
                    invariants[f"row_count_{table_name}"] = (
                        actual_count == int(expected_counts[table_name])
                    )
                    if not invariants[f"row_count_{table_name}"]:
                        failures.append(f"Row count mismatch for {table_name}.")

        from app.models.admin_user import AdminUser
        from app.models.operations import OperationalAlert
        from sqlalchemy.orm import Session as OrmSession

        with OrmSession(engine) as smoke_db:
            smoke_db.scalars(select(AdminUser).limit(1)).all()
            smoke_db.scalars(select(OperationalAlert).limit(1)).all()
            invariants["orm_read"] = True
    except Exception as exc:  # noqa: BLE001
        invariants.setdefault("orm_read", False)
        failures.append(f"smoke check failed: {exc.__class__.__name__}")
    finally:
        engine.dispose()

    ok = not failures and all(invariants.values())
    metadata = dict(record.metadata_json or {})
    metadata["last_restore_drill"] = {
        "status": "passed" if ok else "failed",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "invariants": dict(invariants),
        "failures": list(failures),
        "target_database": target.database,
    }
    record.metadata_json = metadata
    if ok:
        record.restore_tested_at = datetime.now(timezone.utc)
    db.commit()

    return RestoreDrillResult(
        ok=ok,
        invariants=invariants,
        failures=failures,
        alembic_revision=revision,
    )


# ==========================================
# OWNER API DATA HELPERS
# ==========================================


def backup_to_data(record: BackupRecord) -> dict[str, Any]:
    """Credential-free, path-free API representation."""
    return {
        "id": record.id,
        "backup_key": record.backup_key,
        "kind": record.kind.value,
        "status": record.status.value,
        "database_name": record.database_name,
        "size_bytes": record.size_bytes,
        "checksum_sha256": record.checksum_sha256,
        "format": record.format,
        "alembic_revision": record.alembic_revision,
        "offserver_status": record.offserver_status.value,
        "verified_at": record.verified_at,
        "restore_tested_at": record.restore_tested_at,
        "completed_at": record.completed_at,
        "created_at": record.created_at,
        "error_summary": record.error_summary,
    }


def list_backups(
    db: Session,
    *,
    status: BackupStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[BackupRecord], int]:
    from sqlalchemy import func

    query = select(BackupRecord)
    count_query = select(func.count()).select_from(BackupRecord)
    if status is not None:
        query = query.where(BackupRecord.status == status)
        count_query = count_query.where(BackupRecord.status == status)
    total = db.scalar(count_query) or 0
    query = query.order_by(BackupRecord.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(query).all()), total
