# Runbook: Operations Monitoring (Phase 2C — OPS-007..010)

> Audience: OWNER / operator. All collectors are read-only against the
> operational datastore and never touch Telegram, shell, or production
> secrets.

## Components and where they surface

| OPS | Component keys | Endpoint | Collector |
|---|---|---|---|
| OPS-007 Queue | `queue:telegram_actions`, `queue:broadcast_jobs`, `queue:expiry_notifications` | `GET /operations/queues` | `run_queue_health_check` |
| OPS-008 System | `system:disk`, `system:memory`, `system:api_process` | `GET /operations/system` | `run_system_health_check` |
| OPS-009 TLS | `tls:<domain>` | `GET /operations/tls` | `run_tls_health_check` |
| OPS-010 Release | `release:web` | `GET /operations/release` | `run_release_health_check` |

All of them also appear in the unified `GET /operations/health/summary`
(Phase 2A contract).

## One-shot collector

```bash
python scripts/run_operations_checks.py            # one iteration (DB writes: health upserts + alerts)
python scripts/run_operations_checks.py --dry-run  # metrics printed only, no DB writes
```

Scheduling (cron / systemd timer) is a deployment concern; the script is a
single iteration and never daemonizes.

## Threshold configuration (settings)

- `OPS_DISK_WARNING_PERCENT` / `OPS_DISK_CRITICAL_PERCENT` (default 80 / 92)
- `OPS_MEMORY_WARNING_PERCENT` / `OPS_MEMORY_CRITICAL_PERCENT` (default 85 / 95)
- `OPS_TLS_DOMAINS` — comma-separated allowlist; empty disables TLS checks.
  There is deliberately NO API to add hosts at runtime (SSRF-safe).
- `OPS_TLS_WARNING_DAYS` / `OPS_TLS_CRITICAL_DAYS` (default 30 / 7)
- Validation is fail-closed: `0 < warning < critical <= 100` (percent) and
  `0 < critical < warning` (days); invalid values raise.

## Alert lifecycle (deterministic)

- Bad condition → `trigger_alert` creates/updates the alert with the exact
  fingerprint (`queue:<q>:failed`, `queue:<q>:stale`, `system:disk`,
  `system:memory`, `tls:<domain>`, `release:web:drift`). Repeated
  collections only bump `occurrence_count` — no spam.
- Healthy again → only alerts with that SAME fingerprint are auto-resolved.
  Unrelated alerts are never touched.
- Resolution is recorded with a deterministic note; OWNER acknowledges/
  resolves manually when human judgment is required (e.g. ambiguous queue
  items — see `QUEUE_FAILURE_RECOVERY.md`).

## Release identity (OPS-010)

- Expected: `APP_RELEASE_SHA` / `APP_RELEASE_VERSION` (deployment env).
- Running: `APP_RUNNING_SHA` / `APP_RUNNING_VERSION` (defaults to expected).
- DB revision: `SELECT version_num FROM alembic_version`; expected head from
  migration metadata — **no Git executable needed at runtime**.
- States: healthy (no drift) / degraded (metadata missing) / unhealthy
  (sha/version/db_revision mismatch).

## Security invariants

- No shell commands, no `os.system`, no arbitrary PID/host/path scanning.
- API process monitoring reports uptime only (pid excluded from payloads).
- No environment dumps; no credentials in any metadata.
- TLS checks keep certificate verification ENABLED; failure to verify is
  reported `unhealthy`, never bypassed.
