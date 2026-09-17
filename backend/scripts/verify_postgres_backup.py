"""Verify one managed PostgreSQL backup (checksum + manifest consistency).

Read-only over the artifacts; updates BackupRecord.verified_at on success.

Usage:
    python scripts/verify_postgres_backup.py backup-20260917-101500
"""

from __future__ import annotations

import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from app.services.backup_service import MANAGED_KEY_RE

    if len(sys.argv) != 2 or not MANAGED_KEY_RE.fullmatch(sys.argv[1]):
        print("Usage: verify_postgres_backup.py <backup-key>")
        return 2
    backup_key = sys.argv[1]

    from app.db.session import SessionLocal
    from app.services.backup_service import verify_postgres_backup

    session = SessionLocal()
    try:
        try:
            record = verify_postgres_backup(session, backup_key=backup_key)
        except ValueError as exc:
            print(f"VERIFY: FAIL ({exc})")
            return 1
        print(f"VERIFY : PASS {record.backup_key}")
        print(f"SIZE   : {record.size_bytes} bytes")
        print(f"REVISION: {record.alembic_revision}")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
