# CURRENT TASK

**Updated:** 2026-09-18
**Sumber status:** Git/worktree (main @ `5753b9e`). Jika docs dan Git berbeda, Git yang benar.

## DONE

- **Payment Web phase** — DONE / MERGED / STABLE ON MAIN (B05–B07 local parity, B11 E2E-staging verified, B12 production-snapshot rehearsal, B13/B14 closeout).
- **Phase 2A — Ops foundation** — DONE / MERGED / STABLE ON MAIN (`36eea63`): HealthComponent, OperationalAlert (dedupe + PostgreSQL proof), OperationalIncident, migration `a3f6c9b2d5e8`.
- **Phase 2B — Backup + restore foundation** — DONE / MERGED / STABLE ON MAIN (`b6498f3` + `00d1afd`, migration `b7c4d1e9f2a3`): pg_dump custom + SHA256 + manifest bebas-credential, retention konservatif, FilesystemBackupProvider (cloud belum), restore drill isolated dengan guard identitas.
- **Phase 2C — Operational monitoring (OPS-007..010)** — DONE / MERGED / STABLE ON MAIN (`672cc50` + `d46ca8f`, di main):
  - OPS-007 queue health read-only + dead-letter classification (`telegram_actions`, `broadcast_jobs`, `expiry_notifications`); ambiguous delivery tidak pernah auto-retry.
  - OPS-008 disk/memory/process (stdlib only, threshold validated).
  - OPS-009 TLS/domain expiry (configured domains only, verification enabled).
  - OPS-010 release/migration drift (no Git dependency).
  - API `/operations/queues|system|tls|release` (read-only, ADMIN/OWNER) + collector `scripts/run_operations_checks.py`.
  - Evidence: monitoring tests 46 PASS; combined targeted 162 PASS; full backend 1104 PASS / 15 gated skips / 0 failed; collector smoke on real PG PASS; no new migration; production untouched; no Telegram live.
  - Runbooks: `docs/runbooks/QUEUE_FAILURE_RECOVERY.md`, `docs/runbooks/OPERATIONS_MONITORING.md`.
- **Monitor Bot V1 (MON-001..MON-009)** — DONE / MERGED / STABLE ON MAIN (`5753b9e`):
  - MON-001 skeleton: config fail-closed (`MONITOR_BOT_*`), transport injectable + token namespace sendiri, runner `scripts/run_monitor_bot.py` (`--once`, `--dry-run`, loop bersih).
  - MON-002..007 read commands `/status /bots /alerts /queues /backups /incidents` di atas existing domain services (tanpa duplicate logic); `/queues` read-only tanpa retry.
  - MON-008 notifikasi WARNING/CRITICAL dengan dedupe durable (`monitor_alert_deliveries`, migration `f3a7c9e1b5d2`): SENT tidak pernah dikirim ulang (restart-safe), FAILED/AMBIGUOUS backoff, recovery tanpa flood.
  - MON-009 `/ack alert <id>` + `/ack incident <nomor>`: reuse existing acknowledgement service, idempotent, audited atas AdminUser mapped (bukan Telegram username); stale-mapping deny terpusat (final review).
  - MON-010 remote destructive controls: DEFERRED (tidak diimplementasikan).
  - Evidence: Monitor Bot targeted 69 PASS (SQLite + fake transport); PG proof 4 PASS di disposable `viralinmas_ops_test:55446`; combined ops/backup/monitor 231 PASS; full backend 1166 PASS / 16 skipped / 0 failed; `alembic check` clean; backup PG proof 3 PASS; no Telegram live; production untouched.

## PROSES

Tidak ada batch aktif. Menunggu owner memulai next batch.

## BELUM

- MON-010 remote destructive controls (DEFERRED, bukan V1).
- Real cloud off-server connector (OPS-005 live integration).
- Production backup scheduler/cron rollout (deployment terpisah).
- Frontend monitoring page (deferred).
- Production verification/deployment — tetap NOT VERIFIED / NOT DEPLOYED.

## NEXT

- **WEB MILESTONE CLOSEOUT** — batch readiness/closeout Web control-plane sebelum scope bisnis diperluas (sesuai checklist: masih PLANNED): verifikasi status seluruh milestone Payment Web + Phase 2A/2B/2C + Monitor Bot V1 terhadap evidence aktual, tutup gap operasional tersisa (cloud connector/scheduler bila diputuskan, atau catat tetap pending), tanpa production deploy dan tanpa Telegram live di luar kebutuhan kontrak.

## BOUNDARY

- Production: jangan sentuh tanpa izin owner; deployment adalah checkpoint terpisah.
- Telegram live: bukan gate rutin batch; hanya untuk contract kritis mendekati Web siap.
- Git mutation: owner-only; agent STOP sebelum commit/push.
