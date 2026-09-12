# VIRALINMAS Project State

Last updated: 2026-09-12

## Repository and branch

- Active repository: `faiqulhikam07/viralinmas-web`
- Active local workspace: `C:\dev-vir\viralinmas-web`
- Active branch: `wip/b03f-2a-postgres-verification`

## Current milestone

- Current active batch: `B06 — Support Actions`
- B04 backend lifecycle and reservation integrity: local/non-production evidence exists
- B04 frontend promo management: LOCAL COMPLETE / AUTOMATED TESTED / LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS
- B05 backend: LOCAL COMPLETE / AUTOMATED TESTED / DISPOSABLE POSTGRESQL VERIFIED
- B05 frontend/UI dan final browser smoke: dikerjakan/diverifikasi terpisah
- B05 production status: NOT VERIFIED / NOT DEPLOYED
- B06 backend: LOCAL COMPLETE / AUTOMATED TESTED / DISPOSABLE POSTGRESQL VERIFIED
- B06 frontend/Telegram live/production: NOT VERIFIED / NOT DEPLOYED
- B04 production status: NOT VERIFIED / NOT DEPLOYED / OUT OF SCOPE for this checkpoint
- Production verification, live Telegram execution, live migration, and deploy remain outside scope

## Verified CI baseline

The repository already contains a private GitHub automatic audit baseline at [.github/workflows/ci.yml](../../.github/workflows/ci.yml).

The existing workflow already covers the requested safe baseline:

- Backend job on `ubuntu-latest`
- Python `3.12`
- PostgreSQL service for backend test execution
- `APP_ENV=test`
- `TELEGRAM_LIVE_EXECUTION=false`
- Backend dependency install via [backend/requirements.txt](../../backend/requirements.txt)
- Alembic `upgrade head`, `current`, and `check`
- `python -m pytest -q`
- Frontend job on Node `22`
- `npm ci`, `npm run lint`, and `npm run build`
- Deployment configuration validation for shell scripts, Nginx configs, and production environment contract

## Decision for INFRA-CI1

No duplicate CI workflow was created.

Reason:

- The existing workflow already satisfies the requested private-repo automatic audit baseline.
- The existing workflow already runs the intended backend/frontend safety checks without introducing production or Telegram side effects.
- Adding another workflow would duplicate coverage and violate the request to avoid duplicating an existing CI workflow.

## Key evidence reviewed

- [.github/workflows/ci.yml](../../.github/workflows/ci.yml)
- [backend/requirements.txt](../../backend/requirements.txt)
- [backend/pytest.ini](../../backend/pytest.ini)
- [frontend/package.json](../../frontend/package.json)
- [docs/project/CURRENT_TASK.md](CURRENT_TASK.md)

## Notes

- The current workflow is the baseline for private GitHub audit automation.
- B05 backend sudah memakai canonical transaction decision/outbox/finalizer;
  integrasi frontend dan final local OWNER browser smoke masih menjadi gate terpisah.
- B06 backend memakai lifecycle support existing, OWNER-only action API,
  audited Telegram outbox, delivery checkpoint, ambiguous no-resend guard, dan
  PostgreSQL row locking; B07 Rejoin/restore adalah batch berikutnya.
- No production deployment or live Telegram execution is implied by this CI baseline.
