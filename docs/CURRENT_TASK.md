# CURRENT TASK

**Updated:** 2026-09-18
**Sumber status:** Git/worktree (branch `main` @ `8884908`, plus pekerjaan Frontend Redesign Phase 1 yang belum di-commit). Jika docs dan Git berbeda, Git yang benar.

## DONE

- **Payment Web phase** — DONE / MERGED / STABLE ON MAIN (B05–B07 local parity, B11 E2E-staging verified, B12 production-snapshot rehearsal, B13/B14 closeout).
- **Phase 2A — Ops foundation** — DONE / MERGED / STABLE ON MAIN (`36eea63`): HealthComponent, OperationalAlert (dedupe + PostgreSQL proof), OperationalIncident, migration `a3f6c9b2d5e8`.
- **Phase 2B — Backup + restore foundation** — DONE / MERGED / STABLE ON MAIN (`b6498f3` + `00d1afd`, migration `b7c4d1e9f2a3`): pg_dump custom + SHA256 + manifest bebas-credential, retention konservatif, FilesystemBackupProvider (cloud belum), restore drill isolated dengan guard identitas. Kegagalan backup ber-couple ke alert CRITICAL.
- **Phase 2C — Operational monitoring (OPS-007..010)** — DONE / MERGED / STABLE ON MAIN (`672cc50` + `d46ca8f`):
  - OPS-007 queue health read-only + dead-letter classification (`telegram_actions`, `broadcast_jobs`, `expiry_notifications`); ambiguous delivery tidak pernah auto-retry.
  - OPS-008 disk/memory/process (stdlib only, threshold validated).
  - OPS-009 TLS/domain expiry (configured domains only, verification enabled).
  - OPS-010 release/migration drift (no Git dependency).
  - API `/operations/queues|system|tls|release` (read-only, ADMIN/OWNER) + collector `scripts/run_operations_checks.py`.
  - Runbooks: `docs/runbooks/QUEUE_FAILURE_RECOVERY.md`, `docs/runbooks/OPERATIONS_MONITORING.md`.
- **Monitor Bot V1 (MON-001..MON-009)** — DONE / MERGED / STABLE ON MAIN (`5753b9e`):
  - MON-001 skeleton: config fail-closed (`MONITOR_BOT_*`), transport injectable + token namespace sendiri, runner `scripts/run_monitor_bot.py` (`--once`, `--dry-run`, loop bersih).
  - MON-002..007 read commands `/status /bots /alerts /queues /backups /incidents` di atas existing domain services (tanpa duplicate logic); `/queues` read-only tanpa retry.
  - MON-008 notifikasi WARNING/CRITICAL dengan dedupe durable (`monitor_alert_deliveries`, migration `f3a7c9e1b5d2`): SENT tidak pernah dikirim ulang (restart-safe), FAILED/AMBIGUOUS backoff, recovery tanpa flood.
  - MON-009 `/ack alert <id>` + `/ack incident <nomor>`: reuse existing acknowledgement service, idempotent, audited atas AdminUser mapped (bukan Telegram username); stale-mapping deny terpusat.
  - MON-010 remote destructive controls: DEFERRED (tidak diimplementasikan).
- **WEB CONTROL PLANE MILESTONE CLOSEOUT** — DEVELOPMENT MILESTONE COMPLETE / DEVELOPMENT STABLE ON MAIN (`aee44c0` + `8884908`):
  - Audit batch `audit/web-milestone-closeout` (base main `aee44c0`); **production verification & deployment TIDAK diklaim**.
  - Backend: full backend **1173 passed / 16 gated skips / 0 failed**; Alembic single head `f3a7c9e1b5d2`; `alembic check` **No new upgrade operations detected**; migration chain fresh-upgrade → head dan old-head (`a1b2c3d4e5f6`) → head keduanya PASS di PostgreSQL disposable.
  - PostgreSQL disposable proofs dijalankan ulang: Phase 2A ops **7 PASS** (55446), MON-008 monitor **4 PASS** (55446), Phase 2B backup + restore drill **3 PASS** (55447→55448), B12 roundtrip **10 PASS** (55442), B11 payment **36 PASS** + retry/idempotency **7 PASS** (55443).
  - Frontend: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (30 route, static 27/27).
  - RBAC/security boundary: mutation operasional OWNER-only, backup API read-only OWNER, Monitor Bot fail-closed dan destructive command diblok, tidak ada secret literal, hanya `.env.example` yang dilacak.
  - **1 blocker terisolasi diperbaiki:** assertion head kedaluwarsa di `tests/test_payment_b12_postgres_roundtrip.py` (hardcode `a1b2c3d4e5f6`) → sekarang menurunkan head dari metadata migrasi Alembic; terverifikasi 10 PASS.
  - **Defect gated B09B diremediasi:** `tests/test_broadcast_b09b_migration_postgres.py` memakai `REVISION = "a1b2c3d4e5f6"` sementara upgrade memakai `head`.
    Sekarang head di-resolve dari metadata migrasi Alembic (`HEAD_REVISION`) dan rehearsal memakai konstanta historis yang eksplisit (`B09B_REVISION`, `PREVIOUS_REVISION`).
    Terbukti di disposable PostgreSQL 16.15 (127.0.0.1:55449, `viralinmas_b09b_test`): **B09B migration rehearsal 15 PASS** (sebelumnya 3 failed / 12 passed),
    **B09B PG 27 PASS**, **B09B guard unit 184 PASS**.
  - **Temuan penting (dibuktikan, lalu diasersi):** downgrade lintas revisi **tidak atomik**. Dengan `transaction_per_migration=True`, downgrade dari head ke
    `b04f1a2c3d4e` menjalankan dulu downgrade revisi Phase 2B (backup) + Phase 2A (ops) + MON-008 (monitor) yang masing-masing commit, baru kemudian berhenti karena guard B09B menolak.
    Hasil nyata: revision tersisa di `a1b2c3d4e5f6`, tabel `backup_records`/`health_components`/`operational_alerts`/`operational_incidents`/`monitor_alert_deliveries` sudah hilang,
    sementara kolom `broadcast_jobs.audience_package_id`, kedua constraint B09B, dan seluruh baris tetap utuh. Guard B09B hanya melindungi step-nya sendiri.
    Ini bukan bug B09B; sekarang diasersi eksplisit di rehearsal dan dicatat di `docs/architecture/DEPLOYMENT.md`.
  - Temuan kontradiksi docs diperbaiki: `docs/project/MIGRATION_PARITY.md` masih menulis B11 `IN PROGRESS / BLOCKED` dan B12 `MERGE PENDING` padahal keduanya sudah stable on main.
  - **Tidak ada** live Telegram execution, tidak ada akses/mutasi production, tidak ada deployment, tidak ada Git mutation.

## PROSES

- **FRONTEND REDESIGN** — COMPLETE / OWNER MERGE PENDING (branch `feat/frontend-redesign-phase1`, baseline Phase 1 `6604a5b`):
  - **Design system** di `frontend/app/globals.css`: token skala radius/spacing/elevation/typography, focus & interaction state, layer z-index, layout metric, semantic `--sidebar-*`, status + chart token. Palette tetap brand VIRALINMAS.
  - **App shell** (Phase 1): sidebar flush setinggi layar dengan border kanan, grup nav uppercase + chevron, active state pill, topbar sticky dengan breadcrumb `section / halaman`, page body ber-`max-width`; sidebar menjadi drawer off-canvas di ≤800px (backdrop, Escape, scroll-lock, tutup otomatis saat navigasi).
  - **Seluruh primitive bersama di-redesign** sehingga berlaku ke semua 30 route sekaligus: kartu + `cardHeader`, stat/KPI card dengan `--tone`, row `moduleRow`/`moduleList`, tabel (`.transactionTable` + `.dataTable` sebagai satu kontrak), form (`adminForm`), hierarki tombol (primary/secondary/danger/small), pill status 8 varian + `statusDot`/`healthDot`, badge, `errorBox`/`successBox`/`warningBox`/`infoBox`, `emptyState`, `loadingInline` + spinner, segmented control, `chartBox`, page header.
  - **Defect nyata yang ditemukan dan diperbaiki:** (1) primitive menyimpan warna dark-only (`input` `#0f172a`, teks `#f8fafc`) sehingga **light theme rusak** — sekarang token/`color-mix` per tema; (2) `app/analytics/page.tsx` memakai ±15 kelas Tailwind yang tidak pernah didefinisikan (selector periode tidak ter-style) — diganti `segmented` + `chartBox` + `cardSubsection`; (3) `components/health-card.tsx` memakai kelas tak terdefinisi (`cardHeader`, `healthGrid`, `label`) — dibangun primitive-nya; (4) `.eyebrow` (95 pemakaian) dan `.menuBadge.*` hardcoded sehingga kontras light theme rendah — di-token-kan; (5) `.emptyState` terdefinisi dua kali; (6) alias token `--sidebar-surface`/`--status-*` di `:root` selalu resolve ke palette dark — sekarang direstate per tema.
  - **Login** di-redesign penuh (brand mark VIRALINMAS, gradient backdrop, label terasosiasi `htmlFor`/`id`, error `role="alert"`, spinner, `autoFocus`); alur auth tidak berubah.
  - **Runtime source tetap frontend VIRALINMAS**; `package.json` tidak berubah, **Next.js tidak di-upgrade** (tetap `^15.2.0`, React `^19.0.0`), tidak ada dependency baru.
  - **Backend/API contract frozen**: tidak ada file backend/test yang berubah; semua route URL, `lib/api` call, auth/session, redirect, logout, dan aturan RBAC nav dipertahankan persis.
  - Validasi: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (30 route, static 27/27) dan daftar route identik dengan sebelum batch; scan branding AdminCN/ThemeWagon/shadcnstudio = 0; scan runtime import dari `reference/` = 0; scan `TODO/FIXME/HACK/XXX` = 0.
  - Verifikasi visual: halaman login nyata (desktop, dark) + galeri primitive lengkap di kedua tema (dark & light) dirender memakai stylesheet produksi pada dev server yang sama.
  - **Authenticated visual QA PASS (synthetic owner, disposable PostgreSQL):** backend disposable sendiri (`APP_ENV=test`, PostgreSQL 16.15 di `127.0.0.1:55450`, `viralinmas_qa`), OWNER sintetis `qa-visual-owner` yang dibuat agent, data representatif dari `scripts/seed_payment_dev` (8 user, 5 paket, 8 transaksi, 6 entitlement, 2 manual claim) + `scripts.seed_product_catalog`. **Tidak ada secret owner yang dibaca** (`.env` tidak disentuh), tidak ada production.
  - Hasil QA: **semua 23 route statis + 5 route dinamis** ditemukan dan diuji; 23 route statis HTTP 200; sweep ter-autentikasi bersih tanpa error UI, tanpa `unhandledrejection`/`onerror`, tanpa request gagal tak terduga, dan tanpa horizontal overflow di seluruh route yang diuji (dashboard, analytics, bots, admins, audit-logs, bot-blocklist, telegram-actions, seluruh `/payment/*`, detail transaksi/paket/user/claim). Tidak ada halaman ter-autentikasi yang crash atau menampilkan error boundary.
  - Dark **dan** light theme diverifikasi di halaman nyata (bukan hanya galeri): dashboard, tabel paket + form, dan detail transaksi; bug primitive dark-only dari batch sebelumnya **tidak muncul lagi** di halaman ter-autentikasi. Layout mobile (breakpoint ≤800px, terukur pada viewport 562x687) menampilkan drawer off-canvas dengan benar (backdrop, tombol tutup, nav bergrup, logout), dan navigasi dari drawer berpindah halaman; close-on-navigate ada di source (`setMobileNavOpen(false)` pada effect pathname).
  - Re-validasi: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (**29 route**, 23 statis + 6 dinamis); scan branding AdminCN/ThemeWagon/shadcnstudio = 0; scan runtime import `reference/` = 0; scan `TODO/FIXME/HACK/XXX` = 0; scan pola secret = 0. **Tidak ada file source aplikasi yang diubah pada batch QA ini** (hanya docs).
  - **TEMUAN BACKEND (bukan defect redesign, belum diperbaiki — backend read-only pada batch ini):** `GET /api/v1/analytics/overview?period=monthly` mengembalikan **HTTP 500** begitu ada minimal satu baris `transactions` dengan `user_id` terisi. Penyebab: `backend/app/services/analytics_service.py::_get_retention_data` (baris ~196–224) membangun batas bulan dari `datetime.now()` (**naive**) lalu membandingkannya dengan `func.min(PaymentTransaction.created_at)`, sementara kolom `transactions.created_at` adalah `timestamp with time zone` (`DateTime(timezone=True)`) sehingga psycopg mengembalikan datetime **aware** → `TypeError: can't compare offset-naive and offset-aware datetimes` (traceback di log uvicorn). Karena response 500 keluar tanpa header CORS, browser memblokirnya (`net::ERR_FAILED`) dan Dashboard menampilkan banner partial-data "Sebagian data dashboard belum tersedia…"; panel Revenue/Package distribution ikut kosong meski data ada. Reproduksi: DB berisi 1+ transaksi dengan `user_id`. Rekomendasi fix (batch terpisah, satu baris): pakai `datetime.now(timezone.utc)` untuk batas bulan (atau normalkan `created_at` ke naive UTC sebelum dibandingkan) dan tambahkan test regresi. Endpoint lain (`/payment/summary`, `/payment/transactions`, `/audit-logs`, `/health`, `/telegram-actions/summary`) 200.

## BELUM

- **Production verification/deployment** — tetap NOT VERIFIED / NOT DEPLOYED (checkpoint manusia terpisah; preflight + backup + migration review).
- **Real cloud off-server connector (OPS-005 live)** — hanya foundation FilesystemBackupProvider; PRD 8.4 mewajibkan salinan off-server sebelum production.
- **Production backup scheduler/cron rollout** — deployment terpisah.
- **Production auth redesign (AUTH-003..010)** — production phase.
- **MON-010 remote destructive controls** — DEFERRED by design.
- **Frontend monitoring page** — deferred; `/operations/*` sudah read-only dan siap dikonsumsi Monitor Bot.
- **Defect backend analytics (P1, ditemukan saat QA redesign)** — `analytics_service._get_retention_data` membandingkan batas bulan naive dengan `transactions.created_at` yang timezone-aware → `/analytics/overview` **500** ketika ada transaksi dengan `user_id`. Frontend sudah men-degrade dengan benar (banner partial-data), tetapi fitur analytics efektif mati pada DB berisi data. Perbaikan butuh batch backend terpisah + test regresi; **belum** dikerjakan.
- **Sisa suite PostgreSQL gated** yang belum dijalankan di mesin ini (DB disposable belum diprovision): B03E, B03F, B04H, B05, B06, B07, B11 staging, B14.
  B09B sudah ditutup. Jangan provisioning stack asing hanya untuk menghapus skip.
- **Storefront publik (PUB-\*), commerce/customer portal (COM-\*), rental/fleet (RENT-\*), source sale (SRC-\*), Media Bot (MEDIA-\*), Menfess (MEN-\*)** — future scope sesuai PRD.

## NEXT

- **OWNER: review + commit/merge Frontend Redesign** (branch `feat/frontend-redesign-phase1`; perubahan tak ter-commit: `frontend/app/globals.css`, `frontend/components/app-shell.tsx` (Phase 1, sudah commit `6604a5b`), `frontend/app/login/page.tsx`, `frontend/app/analytics/page.tsx`, `frontend/components/health-card.tsx`, `docs/*`).
- Review visual halaman ter-autentikasi di dev server lokal (login dev owner) untuk konfirmasi akhir sebelum merge.
- **Batch backend kecil (blocking analytics):** perbaiki `analytics_service._get_retention_data` (timezone-aware vs naive) + test regresi endpoint `/analytics/overview` pada DB berisi data. Ini satu-satunya defect fungsional yang tersisa dari QA redesign.
- Setelah Phase 1 merge: **Frontend Redesign Phase 2** — redesign halaman detail (dashboard, payment, tabel, login) di atas design system yang sama.
- Setelah frontend, next roadmap batch: **Public Storefront / Commerce foundation** (satu batch, sesuai canonical docs). Remediasi gated B09B sudah selesai, jadi tidak ada lagi prasyarat suite gated.

## BOUNDARY

- Production: jangan sentuh tanpa izin owner; deployment adalah checkpoint terpisah.
- Telegram live: bukan gate rutin batch; hanya untuk contract kritis mendekati Web siap.
- Git mutation: owner-only; agent STOP sebelum commit/push.
- Skips gated PostgreSQL (16) tetap valid selama DB disposable domain-specific belum diprovision; jangan provisioning stack asing hanya untuk menghapus skip.
