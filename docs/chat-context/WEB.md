# WEB Chat Context

Updated: 2026-09-17

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch aktif saat penulisan: `feat/ops03-operational-monitoring`.

## SOURCE OF TRUTH

1. Git/repo aktual (`git status`, branch, log).
2. `docs/CURRENT_TASK.md`.
3. `docs/prd/VIRALINMAS_MASTER_PRD.md`, `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`, `docs/architecture/ARCHITECTURE.md`, `docs/project/DECISIONS.md`.

File ini hanya continuity; bila beda dengan source di atas, source terbaru yang benar.

## DONE

- Payment Web control-plane milestone besar sudah selesai / merged / stabil di main.
- Phase 2A ops foundation selesai / merged.
- Phase 2B backup + restore foundation selesai / merged.

## PROSES

- Operations/monitoring (Phase 2C, OPS-007..010) adalah phase aktif sesuai CURRENT_TASK: local complete / automated tested / merge pending di branch aktif.

## BELUM

- Merge Phase 2C ke main.
- Cloud off-server connector, production backup scheduler, frontend monitoring page.
- Production verification/deployment: NOT VERIFIED / NOT DEPLOYED.

## LAST CHECKPOINT

Phase 2C local complete, automated tested, merge pending; tanpa Telegram live.

## NEXT

- Owner Git checkpoint merge Phase 2C.
- MON-001..MON-009 Monitor Bot konsumsi operations APIs.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
