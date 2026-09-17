"""Create one PostgreSQL custom-format backup (OPS-004).

Fail-closed by default: BACKUP_OUTPUT_DIR must be configured (and must not
be inside the Git repository). Never echoes credentials. APP_ENV=production
is refused in-process.

Usage:
    python scripts/create_postgres_backup.py                  # dry-run
    python scripts/create_postgres_backup.py --execute-backup # real backup
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser(description="Create one PostgreSQL backup.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Show identity and resolved paths; write nothing, dump nothing.",
    )
    mode.add_argument(
        "--execute-backup",
        action="store_true",
        help="Create the backup after all fail-closed guards pass.",
    )
    parser.add_argument("--output-dir", default=None, help="Backup output directory override.")
    args = parser.parse_args()

    from app.core.config import settings
    from app.services.backup_service import (
        backup_dir,
        create_postgres_backup,
        parse_database_identity,
        validate_backup_source,
    )

    try:
        identity = parse_database_identity(settings.database_url)
    except ValueError as exc:
        print(f"IDENTITY: INVALID ({exc})")
        return 2

    print(f"IDENTITY: {identity.safe_label()} (user={identity.user})")
    print(f"APP_ENV  : {settings.app_env}")

    errors = validate_backup_source(
        source_identity=identity,
        expected_host=settings.backup_source_db_host,
        expected_port=settings.backup_source_db_port,
        expected_database=settings.backup_source_db_name,
        expected_user=settings.backup_source_db_user,
        allowed_hosts=settings.backup_source_allowed_hosts,
        forbidden_db_names=settings.backup_forbidden_db_names,
        app_env=settings.app_env,
    )
    if errors:
        for error in errors:
            print(f"GUARD    : REFUSED — {error}")
        return 2

    try:
        directory = backup_dir(args.output_dir)
    except ValueError as exc:
        print(f"OUTPUT   : INVALID ({exc})")
        return 2
    print(f"OUTPUT   : {directory}")

    if not args.execute_backup:
        print("DRY-RUN: no dump created, no DB reads beyond identity parsing.")
        return 0

    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        result = create_postgres_backup(session, output_dir=args.output_dir)
        record = result.record
        if record.status.value != "completed":
            print(f"BACKUP   : FAILED ({record.error_summary})")
            return 1
        print(f"BACKUP   : COMPLETED {record.backup_key}")
        print(f"SIZE     : {record.size_bytes} bytes")
        print(f"CHECKSUM : {record.checksum_sha256}")
        print(f"REVISION : {record.alembic_revision}")
        print(f"OFFSERVER: {record.offserver_status.value}")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
