# WEB Chat Context

Updated: 2026-09-18

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring, Monitor Bot internal.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch saat penulisan: `feat/frontend-redesign-phase1` (HEAD `3b46fcf`) dengan pekerjaan **AdminCN fidelity redesign** belum di-commit di worktree; base `main` @ `8884908` = `origin/main`.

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

- **ADMINCN FIDELITY REDESIGN** — COMPLETE / OWNER MERGE PENDING (menggantikan lapisan visual batch sebelumnya).
  - **Native select dark-theme defect FIXED:** semua native `<select>`/`<option>` Control Plane telah dimigrasikan ke `frontend/components/select.tsx`, Select reusable tanpa dependency baru dengan token popover AdminCN dark/light, 36px/radius/ring, hover/focus/check, disabled option, keyboard, click-outside, dan placement viewport-aware. Scan native-select = 0; lint/tsc/build PASS.
  - **Authenticated Chromium QA PASS:** 22 controls di 11 routes diuji iteratif (API Session Injection -> Next.js SSR) dengan desktop & mobile viewports.
  - Analytics timezone tetap OPEN terpisah.
  - `reference/frontend/admincn/` = visual reference lokal saja (di-`.gitignore`); tidak ada runtime import dari reference. AdminCN juga dijalankan lokal di `localhost:3100` (665 paket) untuk perbandingan berdampingan dengan VIRALINMAS di `localhost:3000`.
  - **Fidelity diambil dari source AdminCN**: `--radius: 0.625rem` + skala `×0.6/×0.8/×1.4` identik, control height `2.25rem` (= `h-9`), badge kotak kompak, tabel flush ke tepi kartu (`py-0`), sidebar `16rem` + rail collapse `3rem`, topbar sticky single bottom border, KPI tile bergaya statistic card AdminCN. Palet tetap brand VIRALINMAS.
  - `frontend/app/globals.css` di-rewrite menyeluruh (≈3.8k baris) di atas vocabulary kelas 29 route; `/payment` diubah ke pola tabel orders AdminCN (`/dashboard/orders`) dengan toolbar + footer pagination dan **tanpa search/filter palsu**; topbar memakai profil avatar + nama bergaya AdminCN; surface `body` light theme diperbaiki.
  - **Final fidelity pass (terukur, bukan klaim visual):** headless Chrome via CDP (Node built-in, tanpa dependency baru) membuka AdminCN `:3100` dan VIRALINMAS `:3000` ter-autentikasi, lalu membandingkan computed style + geometry elemen sejenis di dark & light. Setelah perbaikan: judul kartu 18px/600/28px, sel tabel 8px vertikal, label KPI 18px/600 foreground — menyamai AdminCN; sisanya (radius 14px, kartu padding 24px, ring shadow identik, th 14px/500, badge 12px `2px 6px`/6px, kontrol 36px/8px, sidebar/bagian nav 32px, topbar 57px, label grup nav 12px/500/uppercase/0.6px/50%) sudah identik. Perilaku diverifikasi: login form asli, 7 route, no overflow di 1440x900/768x1024/390x844, drawer mobile buka→navigasi→tutup, kontrol theme Dark→Light lewat UI. Harness temp dihapus.
  - **Temuan baru (P2, belum diperbaiki):** `/analytics` berakhir di dashboard karena `Promise.all([getMe(), getAnalyticsOverview()])` + `router.replace("/login")` pada kegagalan apa pun, memicu rantai `/analytics` → `/login` → `/` akibat backend analytics 500 (P1 di BELUM). Root cause tetap backend; handling frontend perlu dipilah.
  - **Deviasi jujur:** tidak dibuat component layer React baru (AppSidebar/Card/DataTable/dst.) — redesign tetap pada design system kelas existing agar kontrak/business logic beku di seluruh halaman.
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
- **Defect backend analytics (P1)** — FIXED / VERIFIED: retention memakai aware-UTC snapshot + `_as_aware_utc`; `/analytics/overview` 200 pada disposable PG berisi transaksi `user_id` (1178 passed / 16 skipped; 5 regresi baru PASS). **Frontend redirect coupling** juga FIXED: `/analytics` (+ `/bots`, `/audit-logs` yang identik) kini hanya redirect `/login` untuk kegagalan auth; kegagalan data menampilkan error state + retry (CASE A healthy PASS, CASE B forced-500 tetap di `/analytics` PASS).
- Sisa suite PostgreSQL gated yang belum dijalankan di mesin ini (B03E/B03F/B04H/B05/B06/B07/B11 staging/B14); B09B sudah ditutup.
- Storefront publik, commerce/customer portal, rental, source sale, Media Bot, Menfess.

## LAST CHECKPOINT

WEB MILESTONE CLOSEOUT (development level) sudah stable di main; tanpa Telegram live, tanpa production.

## NEXT

- **FRONTEND REDESIGN → COMPLETE / READY FOR OWNER MERGE** (analytics timezone + redirect coupling FIXED / VERIFIED). **NEXT → merge `feat/frontend-redesign-phase1` ke main.**
- OWNER review + commit/merge AdminCN fidelity redesign (branch `feat/frontend-redesign-phase1`, HEAD `3b46fcf`; perubahan tak ter-commit: `frontend/app/globals.css`, `frontend/app/page.tsx`, `frontend/app/payment/page.tsx`, `frontend/components/app-shell.tsx`, `docs/*`).
- Bandingkan berdampingan `localhost:3100` (AdminCN reference) vs `localhost:3000` (VIRALINMAS); environment QA disposable masih hidup sehingga halaman ter-autentikasi bisa dibuka dari Preview.
- Setelah frontend, next roadmap batch: Public Storefront / Commerce foundation.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
- 16 skip gated PostgreSQL valid selama DB disposable domain-specific belum diprovision.
