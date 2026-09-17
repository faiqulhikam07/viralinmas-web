# VIRALINMAS Web — Current Task

**Status:** ACTIVE — PHASE 2C OPERATIONAL MONITORING (LOCAL COMPLETE)
**Updated:** 2026-09-17

## Current focus

**PHASE 2C — OPERATIONAL MONITORING (OPS-007/008/009/010) — LOCAL COMPLETE / AUTOMATED TESTED**

### DONE
- Payment local source/functional closeout — DONE / MERGED / STABLE ON MAIN
- B14 stable main (`bdb0519`, merge chain `6475e69`, `40dd7a3`, Sol/Astra PASS, no migration)
- B11 DONE / MERGED / E2E-STAGING VERIFIED / STABLE ON MAIN (stable main: `1b20b60`)
  - Commits: `9ef15be` (retry and postgres idempotency) + `94709e9` (staging execution gate hardening) + `1b20b60` (stable main checkpoint)
  - Automated: B11 pack 62 PASS, B11 PostgreSQL 43 PASS, staging/transaction subset 181 PASS (2 foreign gated skips), full backend 970 PASS (10 foreign dedicated-DB skips / 0 failed)
  - Local staging rehearsal: dedicated PostgreSQL (`viralinmas_b11_staging`), preflight PASS, isolated from automated test DB, seeder idempotent, worker dry-run zero mutation, verifier PASS
  - Controlled live staging reject: dedicated staging bot & recipient verified, exactly 1 eligible live reject action, worker first execution Processed: 1, recipient confirmed Telegram reject message received, transaction -> rejected, action -> completed (`attempt_count = 1`, `completed_at` present, `last_error` absent), `reject.finalize` audit count = exactly 1, entitlement count = 0, verifier PASS, rerun/second verification owner-confirmed safe, production untouched
- B12: DONE / MERGED / PRODUCTION-SNAPSHOT REHEARSAL VERIFIED / STABLE ON MAIN
  - Commits: `265a051` (implementation/tests) + `fbd52ee` (rehearsal readiness checkpoint) + `e4fd44b` (rehearsal closeout stable main checkpoint)
  - Latest AVAILABLE canonical production backup: 2026-09-14 (`VIRALINMAS-DOMAINESIA-BACKUP-2026-09-14.tar.gz`)
  - Backup checksum verified (SHA256: `f1509251dcebb5952318596dabe1530f9bb2e24908b97fe6713234a0e66120fa`)
  - Restore performed only into disposable local B12 PostgreSQL (`viralinmas_b12_test`, port 55442)
  - Snapshot Alembic revision: `44e43b77a691`
  - Upgraded successfully to latest Web head: `a1b2c3d4e5f6` (`44e43b77a691` → `7c9d2b4e6f10` → `8e2f91c6b4a0` → `b04f1a2c3d4e` → `a1b2c3d4e5f6`)
  - Alembic check clean: No new upgrade operations detected
  - Core table row counts preserved (users: 668, vip_packages: 5, transactions: 161, transaction_items: 19, member_links: 379, manual_claims: 0, vip_entitlements: 344, broadcast_jobs: 0, promos: 2)
  - Schema, constraint, and index checks PASS (columns `duration_days`, `expires_at`, `is_active`, `execution_requested_by`, `execution_requested_at`, `audience_package_id`, table `expiry_notifications`, constraints `ck_vip_packages_duration_days`, `ck_broadcast_jobs_audience`, `ck_broadcast_jobs_package_id_consistency`, unique constraints/indexes preserved)
  - Migration semantics verified: `duration_days` NULL, `expires_at` NULL, `expiry_notifications` count 0, existing `promos` `is_active=true`, `audience_package_id` NULL
  - Web ORM read smoke PASS (PaymentUser, VipPackage, PaymentTransaction, TransactionItem, MemberLink, ManualClaim, VipEntitlement)
  - Live production untouched; deployment NOT performed
  - Merged and stable on main (`e4fd44b`)
- Payment Web phase operational gates (B11 controlled staging reject + B12 production-snapshot rehearsal) closed and stable on main; no longer active blockers.

### PROSES
- **PHASE 2C — OPERATIONAL MONITORING — LOCAL COMPLETE / AUTOMATED TESTED / MERGE PENDING:**
  - OPS-007 Queue failure/dead-letter — LOCAL COMPLETE (read-only QueueHealthSummary over telegram_actions/broadcast_jobs/expiry_notifications; pending/processing/stale/failed/retryable/ambiguous/oldest-age per queue; ambiguous delivery evidence EXCLUDED from retryable and escalated CRITICAL — never auto retried; existing fail-closed worker semantics untouched; runbook `docs/runbooks/QUEUE_FAILURE_RECOVERY.md`)
  - OPS-008 Resource monitoring — LOCAL COMPLETE (stdlib-only: shutil.disk_usage + /proc/meminfo atau GlobalMemoryStatusEx, no psutil/shell; disk/memory thresholds validated 0<warning<critical<=100; `system:api_process` uptime only — pid excluded from payloads)
  - OPS-009 TLS/domain expiry — LOCAL COMPLETE (stdlib ssl probe verification ENABLED; configured domains only via OPS_TLS_DOMAINS, no arbitrary-host API — SSRF-safe; expiry thresholds validated 0<critical<warning days; network failure -> unhealthy + deduped alert)
  - OPS-010 Release drift — LOCAL COMPLETE (APP_RELEASE_SHA/VERSION vs APP_RUNNING_*; DB revision dari alembic_version vs expected head dari migration metadata — no Git executable; healthy/degraded/unhealthy mapping)
  - Unified: `resolve_alerts_by_fingerprints` deterministic recovery (bad -> dedupe same fingerprint, healthy -> resolve same fingerprint only); 4 read-only APIs `/operations/queues|system|tls|release` (ADMIN/OWNER, viewer/unauth blocked); collector `scripts/run_operations_checks.py` + `--dry-run`; runbook `docs/runbooks/OPERATIONS_MONITORING.md`
  - Evidence: monitoring tests 46 PASS (40 service + 6 API); combined targeted 162 PASS (ops+backup+monitoring incl. real PG 55446 proof); collector smoke on real PG PASS (queues healthy, release db_revision == head `b7c4d1e9f2a3`, memory 89% observed -> alert contract exercised); full backend 1104 PASS / 15 gated skips / 0 failed; no new migration (reuses Phase 2A schema + partial unique index); production untouched; no Telegram live; no deployment

- **PHASE 2B — BACKUP + RESTORE FOUNDATION — LOCAL COMPLETE / AUTOMATED TESTED / MERGE PENDING:**
  - OPS-004 Automated PostgreSQL backup — LOCAL COMPLETE / REAL POSTGRESQL VERIFIED (BackupRecord model + migration `b7c4d1e9f2a3`; pg_dump custom-format via `scripts/create_postgres_backup.py` with dry-run default; SHA256 checksum + credential-free manifest; exact configured and connected source identity verified before execution; retention keep-last/keep-days menggunakan irisan seluruh rule aktif dan timestamp canonical dari backup key, bukan filesystem mtime; complete managed-artifact-only deletion; production-like source refused; output dir refused inside Git repo)
  - OPS-005 Off-server backup foundation — LOCAL COMPLETE (FilesystemBackupProvider roundtrip upload/verify; delete refuses unmanaged keys; no real Drive connector claimed)
  - OPS-006 Restore drill — LOCAL COMPLETE / REAL POSTGRESQL VERIFIED (dedicated source `viralinmas_ops_backup_test` @ 127.0.0.1:55447 dan dedicated restore target `viralinmas_ops_restore_test` @ 127.0.0.1:55448; checksum verify -> exact target/connected identity guard -> schema reset -> pg_restore -> Alembic revision + row-count + ORM smoke invariants; failure/success verification state persisted, `restore_tested_at` hanya dicatat saat PASS; drill proven twice incl. reset contract; guards refuse production names, non-loopback hosts, identity mismatch, empty target URL, dan source/target pada endpoint yang sama)
  - Evidence: retention focused 10 PASS; backup targeted 78 PASS; operations regression 53 PASS (131 combined); real PostgreSQL proof 3 PASS (real pg_dump custom-format, corrupt-dump rejection, pg_restore twice, data-bearing downgrade fail-closed + clean downgrade/re-upgrade); full backend 1058 PASS / 15 gated skips / 0 failed; `alembic current` = `b7c4d1e9f2a3 (head)`; `alembic check` CLEAN; compileall PASS; production untouched; no Telegram live; no deployment

### CLOSED
- PHASE 2A — OPS FOUNDATION — DONE / MERGED / STABLE ON MAIN (`36eea63`):
  - OPS-001 Unified health/heartbeat model — DONE / MERGED / STABLE ON MAIN (HealthComponent upsert: healthy/degraded/unhealthy/unknown, status_changed_at, consecutive_failures, last_seen_at; bot heartbeat integration reuses BotRegistry effective status; database self-check; GET health summary/components ADMIN/OWNER + POST record OWNER-only)
  - OPS-002 Alert severity/lifecycle — DONE / MERGED / POSTGRESQL VERIFIED / STABLE ON MAIN (INFO/WARNING/CRITICAL; fingerprint dedupe via partial unique index ACTIVE/ACKNOWLEDGED; occurrence escalation no-downgrade; IntegrityError race retry -> exactly one active row on real PG; resolve-then-retrigger fresh alert; OWNER-only + audited)
  - OPS-003 Incident lifecycle — DONE / MERGED / STABLE ON MAIN (open/acknowledged/resolved incl. explicit OPEN->RESOLVED, idempotent ack/resolve, no silent reopen, INC-YYYYMMDD-NNNN, alert linkage validated, OWNER-only mutations + audit)
  - Evidence: service tests 34 PASS; operations/API suite 52 PASS; real PostgreSQL proof 7 PASS (fresh disposable PG 16 `viralinmas_ops_test` @ 127.0.0.1:55446: migration to head, partial index semantics, race dedupe, member-name enums); full backend 979 PASS / 14 expected gated skips / 0 failed; migration `a3f6c9b2d5e8`; `alembic check` CLEAN; production untouched; no Telegram live; no deployment

### BELUM
- Real Google Drive off-server connector (adapter-ready only; not claimed)
- Frontend monitoring page (deferred; Monitor Bot consumes the APIs first)
- NEXT: MON-001..MON-009 MONITOR BOT
- Phase 2 later: MON-010
- Production verification/deployment (remains NOT VERIFIED / NOT DEPLOYED; separate operational phase)
