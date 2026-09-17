# WEB Chat Context

Updated: 2026-09-18

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring, Monitor Bot internal.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch saat penulisan: `feat/frontend-redesign-phase1` (Phase 1 commit `6604a5b`) dengan pekerjaan **Frontend Redesign** lanjutan belum di-commit di worktree; base main `8884908`.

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

- **FRONTEND REDESIGN** — COMPLETE / OWNER MERGE PENDING.
  - `reference/frontend/admincn/` = visual reference lokal saja (di-`.gitignore`); tidak ada runtime import dari reference.
  - Design token foundation + AppShell (sidebar flush + grup nav uppercase, topbar sticky dengan breadcrumb, page body ber-`max-width`); sidebar menjadi drawer off-canvas di ≤800px.
  - Seluruh primitive bersama di-redesign sehingga berlaku ke semua 30 route: kartu/`cardHeader`, stat/KPI card, `moduleRow`, tabel (`.transactionTable` + `.dataTable`), form `adminForm`, hierarki tombol, pill status + `statusDot`/`healthDot`, `errorBox`/`successBox`/`warningBox`/`infoBox`, `emptyState`, `loadingInline` + spinner, segmented control, `chartBox`.
  - **Light theme diperbaiki**: primitive sebelumnya menyimpan warna dark-only (`input #0f172a`, teks `#f8fafc`) sehingga light mode rusak; sekarang token/`color-mix` per tema. `.emptyState` duplikat digabung.
  - **Defect diperbaiki**: kelas Tailwind mati di `app/analytics/page.tsx`; kelas tak terdefinisi di `components/health-card.tsx`; `.eyebrow` & `.menuBadge.*` hardcoded; alias token `--sidebar-surface`/`--status-*` salah resolve di light theme.
  - **Login** di-redesign (brand mark VIRALINMAS, label `htmlFor`/`id`, error `role="alert"`, spinner) tanpa mengubah alur auth.
  - Runtime tetap frontend VIRALINMAS: `package.json` tidak berubah, Next.js tetap `^15.2.0`, React `^19.0.0`, tanpa dependency baru; tidak ada file backend/test yang berubah.
  - Validasi: eslint PASS, tsc --noEmit PASS, next build PASS (29 route: 23 statis + 6 dinamis, daftar route identik); branding/reference scan 0; TODO scan 0.
  - **Authenticated visual QA PASS** dengan backend disposable sendiri (PostgreSQL 16.15 `127.0.0.1:55450`/`viralinmas_qa`, `APP_ENV=test`) + OWNER sintetis `qa-visual-owner` + data `seed_payment_dev`/`seed_product_catalog`. Tidak ada `.env` owner yang dibaca, tidak ada production, tidak ada live Telegram.
  - Cakupan: 23 route statis (semua 200) + 5 route dinamis diuji; bersih dari error UI, console error, request gagal tak terduga, dan horizontal overflow; dark & light theme di halaman nyata; mobile (≤800px) drawer/nav benar. Tidak ada source aplikasi yang diubah saat QA.
  - **TEMUAN BACKEND (belum diperbaiki, backend read-only):** `/analytics/overview` **500** bila ada transaksi dengan `user_id` — `analytics_service._get_retention_data` membandingkan batas bulan naive (`datetime.now()`) dengan `transactions.created_at` yang timezone-aware (`DateTime(timezone=True)`); response 500 tanpa header CORS → browser `ERR_FAILED` → Dashboard menampilkan banner partial-data. Fix direkomendasikan: `datetime.now(timezone.utc)` (atau normalisasi naive UTC) + test regresi.

## BELUM

- Production verification/deployment: NOT VERIFIED / NOT DEPLOYED.
- Real cloud off-server connector (OPS-005 live) dan production backup scheduler/cron.
- Frontend monitoring page (deferred; `/operations/*` sudah read-only).
- **Defect backend analytics (P1)** — `/analytics/overview` 500 pada DB berisi transaksi (timezone naive vs aware); frontend sudah degrade dengan benar, fix butuh batch backend terpisah + test regresi.
- Sisa suite PostgreSQL gated yang belum dijalankan di mesin ini (B03E/B03F/B04H/B05/B06/B07/B11 staging/B14); B09B sudah ditutup.
- Storefront publik, commerce/customer portal, rental, source sale, Media Bot, Menfess.

## LAST CHECKPOINT

WEB MILESTONE CLOSEOUT (development level) sudah stable di main; tanpa Telegram live, tanpa production.

## NEXT

- **Batch backend kecil:** perbaiki timezone `analytics_service._get_retention_data` + test regresi `/analytics/overview`.
- OWNER review + commit/merge Frontend Redesign (branch `feat/frontend-redesign-phase1`; perubahan ada di worktree).
- Frontend Redesign Phase 2: redesign halaman detail (dashboard, payment, tabel, login) di atas design system yang sama.
- Setelah frontend, next roadmap batch: Public Storefront / Commerce foundation.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
- 16 skip gated PostgreSQL valid selama DB disposable domain-specific belum diprovision.
