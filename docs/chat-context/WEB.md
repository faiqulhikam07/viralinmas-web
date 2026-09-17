# WEB Chat Context

Updated: 2026-09-18

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring, Monitor Bot internal.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch saat penulisan: `main` @ `8884908` (milestone closeout sudah merged), plus pekerjaan **Frontend Redesign Phase 1** yang belum di-commit di worktree.

## SOURCE OF TRUTH

1. Git/repo aktual (`git status`, branch, log).
2. `docs/CURRENT_TASK.md`.
3. `docs/prd/VIRALINMAS_MASTER_PRD.md`, `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`, `docs/architecture/ARCHITECTURE.md`, `docs/project/DECISIONS.md`.

File ini hanya continuity; bila beda dengan source di atas, source terbaru yang benar.

## DONE

- Payment Web control-plane milestone besar sudah selesai / merged / stabil di main.
- Phase 2A ops foundation selesai / merged (`36eea63`).
- Phase 2B backup + restore foundation selesai / merged (`b6498f3` + `00d1afd`).
- Phase 2C operations/monitoring (OPS-007..010) selesai / merged / stabil di main (`672cc50` + `d46ca8f`).
- Monitor Bot V1 (MON-001..MON-009) selesai / merged / stabil di main (`5753b9e`). MON-010 DEFERRED.
- **WEB MILESTONE CLOSEOUT selesai pada level development dan sudah STABLE ON MAIN** (`aee44c0` + `8884908`): full backend 1173 passed / 16 gated skips / 0 failed; Alembic single head `f3a7c9e1b5d2` + `alembic check` clean; PostgreSQL disposable proofs (ops 7, monitor 4, backup 3, B12 10, B11 36+7) PASS; frontend eslint/tsc/build PASS. Production tetap NOT VERIFIED / NOT DEPLOYED.
- **Gated B09B diremediasi**: `test_broadcast_b09b_migration_postgres.py` tidak lagi hardcode head (memakai `HEAD_REVISION` dari metadata migrasi Alembic + konstanta historis `B09B_REVISION`/`PREVIOUS_REVISION`). Terverifikasi di disposable PostgreSQL 16.15 (55449): B09B migration rehearsal 15 PASS, B09B PG 27 PASS, guard unit 184 PASS. Temuan: downgrade lintas revisi tidak atomik — guard hanya melindungi step-nya sendiri.

## PROSES

- **FRONTEND REDESIGN PHASE 1 — Design system + App shell** — IN PROGRESS / OWNER MERGE PENDING.
  - `reference/frontend/admincn/` = visual reference lokal saja (di-`.gitignore`); tidak ada runtime import dari reference.
  - Design token foundation + AppShell redesign (sidebar flush + grup nav uppercase, topbar sticky dengan breadcrumb, page body ber-`max-width`) di `frontend/app/globals.css` + `frontend/components/app-shell.tsx`.
  - Sidebar menjadi drawer off-canvas di ≤800px.
  - Runtime tetap frontend VIRALINMAS: `package.json` tidak berubah, Next.js tetap `^15.2.0`, React `^19.0.0`, tanpa dependency baru.
  - Backend/API contract frozen; route URL/auth/RBAC nav tidak berubah.
  - Validasi: eslint PASS, tsc --noEmit PASS, next build PASS (30 route).

## BELUM

- Production verification/deployment: NOT VERIFIED / NOT DEPLOYED.
- Real cloud off-server connector (OPS-005 live) dan production backup scheduler/cron.
- Frontend monitoring page (deferred; `/operations/*` sudah read-only).
- Sisa suite PostgreSQL gated yang belum dijalankan di mesin ini (B03E/B03F/B04H/B05/B06/B07/B11 staging/B14); B09B sudah ditutup.
- Storefront publik, commerce/customer portal, rental, source sale, Media Bot, Menfess.

## LAST CHECKPOINT

WEB MILESTONE CLOSEOUT (development level) sudah stable di main; tanpa Telegram live, tanpa production.

## NEXT

- OWNER review + commit/merge Frontend Redesign Phase 1 (branch `feat/frontend-redesign-phase1` masih perlu dibuat; perubahan ada di worktree).
- Frontend Redesign Phase 2: redesign halaman detail (dashboard, payment, tabel, login) di atas design system yang sama.
- Setelah frontend, next roadmap batch: Public Storefront / Commerce foundation.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
- 16 skip gated PostgreSQL valid selama DB disposable domain-specific belum diprovision.
