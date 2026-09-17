# WEB Chat Context

Updated: 2026-09-17

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch aktif saat penulisan: `main` @ `5753b9e`.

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
- Monitor Bot V1 (MON-001..MON-009) selesai / merged / stabil di main. MON-010 DEFERRED.

## PROSES

Tidak ada batch aktif. Next: WEB MILESTONE CLOSEOUT.

## BELUM

- Cloud off-server connector, production backup scheduler, frontend monitoring page.
- Production verification/deployment: NOT VERIFIED / NOT DEPLOYED.

## LAST CHECKPOINT

Monitor Bot V1 merged/stable on main @ `5753b9e`; tanpa Telegram live.

## NEXT

- WEB MILESTONE CLOSEOUT.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
