# WEB Chat Context

Updated: 2026-09-17

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch aktif saat penulisan: `feat/monitor-bot-v1` (dibuat dari main `522054e`; Phase 2C sudah di main).

## SOURCE OF TRUTH

1. Git/repo aktual (`git status`, branch, log).
2. `docs/CURRENT_TASK.md`.
3. `docs/prd/VIRALINMAS_MASTER_PRD.md`, `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`, `docs/architecture/ARCHITECTURE.md`, `docs/project/DECISIONS.md`.

File ini hanya continuity; bila beda dengan source di atas, source terbaru yang benar.

## DONE

- Payment Web control-plane milestone besar sudah selesai / merged / stabil di main.
- Phase 2A ops foundation selesai / merged.
- Phase 2C operations/monitoring (OPS-007..010) selesai / merged / stabil di main.
- Phase 2B backup + restore foundation selesai / merged.

## PROSES

- Monitor Bot V1 (MON-001..MON-009) adalah phase aktif: local complete / automated tested / merge pending di branch aktif. MON-010 DEFERRED.

## BELUM

- Merge Monitor Bot V1 ke main.
- Cloud off-server connector, production backup scheduler, frontend monitoring page.
- Production verification/deployment: NOT VERIFIED / NOT DEPLOYED.

## LAST CHECKPOINT

Monitor Bot V1 local complete, automated tested (targeted 69 + PG proof 4 + full backend 1166 PASS), merge pending; tanpa Telegram live.

## NEXT

- Owner Git checkpoint merge Monitor Bot V1.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
