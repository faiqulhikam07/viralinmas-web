# CURRENT TASK

**Updated:** 2026-09-17
**Sumber status:** Git/worktree (`feat/ops03-operational-monitoring`, HEAD `672cc50`). Jika docs dan Git berbeda, Git yang benar.

## DONE

- **Payment Web phase** — DONE / MERGED / STABLE ON MAIN (B05–B07 local parity, B11 E2E-staging verified, B12 production-snapshot rehearsal, B13/B14 closeout).
- **Phase 2A — Ops foundation** — DONE / MERGED / STABLE ON MAIN (`36eea63`): HealthComponent, OperationalAlert (dedupe + PostgreSQL proof), OperationalIncident, migration `a3f6c9b2d5e8`.
- **Phase 2B — Backup + restore foundation** — DONE / MERGED / STABLE ON MAIN (`b6498f3` + `00d1afd`, migration `b7c4d1e9f2a3`): pg_dump custom + SHA256 + manifest bebas-credential, retention konservatif, FilesystemBackupProvider (cloud belum), restore drill isolated dengan guard identitas.

## PROSES

- **Phase 2C — Operational monitoring (OPS-007..010)** — LOCAL COMPLETE / AUTOMATED TESTED / MERGE PENDING (commit `672cc50` di branch ini):
  - OPS-007 queue health read-only + dead-letter classification (`telegram_actions`, `broadcast_jobs`, `expiry_notifications`); ambiguous delivery tidak pernah auto-retry.
  - OPS-008 disk/memory/process (stdlib only, threshold validated).
  - OPS-009 TLS/domain expiry (configured domains only, verification enabled).
  - OPS-010 release/migration drift (no Git dependency).
  - API `/operations/queues|system|tls|release` (read-only, ADMIN/OWNER) + collector `scripts/run_operations_checks.py`.
  - Evidence: monitoring tests 46 PASS; combined targeted 162 PASS; full backend 1104 PASS / 15 gated skips / 0 failed; collector smoke on real PG PASS; no new migration; production untouched; no Telegram live.
  - Runbooks: `docs/runbooks/QUEUE_FAILURE_RECOVERY.md`, `docs/runbooks/OPERATIONS_MONITORING.md`.

## BELUM

- Merge Phase 2C ke main (owner Git checkpoint).
- Real cloud off-server connector (OPS-005 live integration).
- Production backup scheduler/cron rollout (deployment terpisah).
- Frontend monitoring page (deferred; Monitor Bot konsumsi API dulu).
- Production verification/deployment — tetap NOT VERIFIED / NOT DEPLOYED.

## NEXT

- MON-001..MON-009 Monitor Bot (konsumsi operations APIs).
- MON-010 menyusul di Phase 2.

## BOUNDARY

- Production: jangan sentuh tanpa izin owner; deployment adalah checkpoint terpisah.
- Telegram live: bukan gate rutin batch; hanya untuk contract kritis mendekati Web siap.
- Git mutation: owner-only; agent STOP sebelum commit/push.
