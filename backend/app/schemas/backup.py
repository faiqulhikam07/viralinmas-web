from datetime import datetime
from typing import Literal

from pydantic import BaseModel


# Backup Schemas (Phase 2B) — credential-free, path-free representations.
# local filesystem paths and storage roots are NEVER exposed; only the
# managed backup_key / filename stem.
class BackupData(BaseModel):
    id: int
    backup_key: str
    kind: Literal["postgres_custom"]
    status: Literal["running", "completed", "failed"]
    database_name: str
    size_bytes: int | None = None
    checksum_sha256: str | None = None
    format: str
    alembic_revision: str | None = None
    offserver_status: Literal["pending", "uploaded", "failed", "skipped"]
    verified_at: datetime | None = None
    restore_tested_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    error_summary: str | None = None
