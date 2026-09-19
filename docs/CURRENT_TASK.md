# CURRENT TASK

**Updated:** 2026-09-19
**Sumber status:** Git (branch `feat/payment-web-finalization-v2`, base `656ec75`; P11 / RENT-002 DONE / MERGED / STABLE ON MAIN @ `656ec75`). Jika docs dan Git berbeda, Git yang benar.

## DONE

- **P12 / PAY-022 — PAYMENT WEB FINALIZATION / LATEST PAYMENT PARITY V2** — DONE / LOCAL VERIFIED (branch `feat/payment-web-finalization-v2`, base `656ec75`; Payment reference: `payment-bot` main @ `93281f3`):
  - PAY-022 Broadcast Selective Parity Cleanup diimplementasikan sebagai write/read contract split: NEW broadcast job hanya menerima `all_users` ("Semua User Bot") dan `active_members` ("Semua User / Member VIP"); audience legacy `pending`/`package` ditolak (422) di schema dan boundary API; historical job `pending`/`package` tetap readable, dispatchable, dan recipient snapshot lama tetap usable tanpa rewrite dan tanpa migration baru.
  - Tanpa migration P12: Alembic single head tetap `1e2f3a4b5c6d`; `alembic check` clean.
  - Disposable PostgreSQL 18.4 proof PASS (`127.0.0.1:55480` / `viralinmas_pay022_test`, trust-auth; cluster owner 5432 dan cluster lain 55471 tidak disentuh): fresh `alembic upgrade head` → single head, `alembic check` clean, PAY-022 end-to-end 12 checks PASS (schema/HTTP reject legacy, all_users + active_members accepted, active_members population semantics expired/revoked/staff/blocklist/dedupe, DB constraint legacy accepted & invalid rejected, legacy read list/detail, legacy recipient snapshot claimable oleh worker, legacy dispatch, no destructive historical rewrite, legacy derivation intact, RBAC admin 403); B09B PostgreSQL suite **27 passed** pada cluster yang sama. Cluster di-stop dan dihapus setelah proof.
  - Tests: PAY-022 contract **31 PASS**; broadcast audience parity **32 PASS**; B09B hardening **31 PASS**; payment transaction recovery regression **19 PASS** (termasuk 2 regresi promo-release at-most-once per decision); full backend **1328 passed / 17 skipped** (sesuai expected, tanpa collection error).
  - Frontend: `npm run lint` PASS; `tsc --noEmit` PASS; production build PASS (38 route).
  - Browser QA (Playwright + Edge headless, frontend `next start` produksi isolated, backend `APP_ENV=test` di :8001, DB disposable yang sama): OWNER dan ADMIN pada 1440x900, 768x1024, 390x844 — **6/6 PASS**; hanya audience baru yang selectable di plan form; label legacy `Pending (legacy)` / `Package (legacy) #5` readable di job list; end-to-end plan submit + dispatch legacy job (konfirmasi SEND) sukses di desktop OWNER; ADMIN di-redirect dari route OWNER-only dan tidak melihat form plan; mutation controls tetap RBAC; tanpa horizontal overflow; tanpa console/runtime error tidak terduga (401 session-probe anonim dan 403 RBAC adalah perilaku by-design).
  - Recovery audit Payment `93281f3` ("fix(payment): repair recovery VIP group mapping"): perbaikan `cursor` bug pada `services/recovery_service.py::_current_vip_group_ids()` milik payment-bot (kini memakai `get_all_packages()`); behavioral delta hanya di payment-bot, tidak menyentuh arsitektur/contract WEB, **WEB tidak terdampak dan tidak memerlukan source change**; tidak ada Telegram recovery scan yang disalin ke WEB.
  - Intentional Telegram-only (by design, bukan gap): Channel/Grup broadcast, Test ke Saya, dan premium/custom emoji capture tetap Telegram-native. WEB tetap memiliki channel management sendiri (`/admin/payment/channels`, retire/reactivate V1) — yang Telegram-only hanya tiga fitur di atas, bukan seluruh channel management.
  - Payment WEB exit: development finalizable. Production-only gates tersisa: production payment-provider/live callback verification (provider canonical belum dibuktikan), deployment, dan production migration verification. Tidak ada gateway/provider spesifik yang diklaim.
  - Tidak ada token/secret/credential yang dibaca, Telegram API call live, production access, deployment, atau Git mutation.

- **P11 / RENT-002 — BOTINSTANCE CONTROL PLANE V1** — DONE / MERGED / STABLE ON MAIN @ `656ec75`:
  - `BotInstance` adalah metadata control-plane terpisah dari `BotDefinition`, `BotRegistry`, runtime process, provisioning, dan Subscription; ownership eksplisit `customer` atau `internal`; immutable `instance_key`; optional release pointer tervalidasi terhadap definition; lifecycle minimum active/inactive; tanpa hard delete.
  - Migration PostgreSQL `1e2f3a4b5c6d` (revises `07b2b6590059`): FK Customer/Definition/Release `RESTRICT`, ownership CHECK, unique key, dan index list/filter. Metadata model P10/P11 juga diselaraskan dengan unique-constraint + non-unique index migration sehingga `alembic check` clean.
  - API/service: OWNER create + lifecycle mutation idempotent dan audited; ADMIN read-only; anonim ditolak. Frontend `/admin/bot-instances` + `/admin/bot-instances/[id]`, nav minimal, customer/internal display, create/detail/lifecycle OWNER, dan pesan control-plane-only.
  - Targeted **21 passed**; full backend **1294 passed / 17 skipped** (baseline 1273/17 + 21 test, tanpa collection error). Frontend eslint, `tsc --noEmit`, dan production build PASS.
  - Disposable PostgreSQL 18 proof PASS pada `127.0.0.1:55452` / `viralinmas_p11_test`: fresh upgrade → `1e2f3a4b5c6d`, single head, `alembic check` clean, downgrade ke `07b2b6590059` + re-upgrade, customer/internal create, invalid FK, duplicate key, release mismatch, ownership/lifecycle, delete restriction, audit safety, dan no BotRegistry side effect. Cluster/database sudah dihentikan dan dihapus.
  - Browser QA synthetic PASS untuk OWNER dan ADMIN pada 1440×900, 768×1024, dan 390×844: list/detail/create/validation/lifecycle/read-only controls, tanpa horizontal page overflow; bot-instance routes tidak mencatat console error.
  - Tidak ada token/secret/credential, Telegram API call, runtime process, provisioning, Subscription, production access, deployment, atau Git mutation.

- **P10 / RENT-001 — BOT DEFINITION / RELEASE METADATA V1** — DONE / MERGED / STABLE ON MAIN @ `04268b2`:
  - `BotDefinition` (immutable key, FK ke `Product`, no duplicate product) + `BotDefinitionRelease` (version unique per definition, runtime_metadata JSONB non-secret, single-current-per-definition enforced by partial unique index).
  - Owner-only management API: CRUD definition, CRUD releases, activate/deactivate lifecycle, current release toggle.
  - RBAC: OWNER mutasi, ADMIN read-only, anonim 401.
  - Audit: all mutations logged (`rental.bot_definition.*`, `rental.bot_release.*`).
  - Migration `07b2b6590059` (revises `a41f8c2d7e90`): tables `bot_definitions`, `bot_definition_releases` with constraints, indexes, FKs.
  - Targeted tests 14/14 PASS (creation, duplicate key/version rejection, FK validation, lifecycle, runtime_metadata validation, single-current enforcement, RBAC, audit, no BotInstance side effects, no secret fields).
  - Full backend regression: **1273 passed / 17 skipped** dengan explicit test environment; perbedaan hasil sebelumnya berasal dari missing `DATABASE_URL`, bukan regression P10.
  - Frontend gates: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (37 routes).
  - No token/secret fields, no BotInstance/provisioning, no Telegram/runtime mutation.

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

## DONE (LANJUTAN)

- **ADMINCN FIDELITY REDESIGN + CUSTOM SELECT + ANALYTICS BLOCKER** — DONE / MERGED / STABLE ON MAIN (`5b7cc37` + `c4052e0`, fast-forward merged; main @ `267d9d5`):
  - **AdminCN fidelity redesign complete:** `frontend/app/globals.css` rewrite di atas vocabulary kelas 29 route (token `--radius: 0.625rem`, control 36px, sidebar 16rem, topbar 57px sticky, kartu radius 14px + padding 24px, tabel flush, badge kompak); dark **dan** light terverifikasi di halaman nyata; `package.json` tidak berubah (Next.js `^15.2.0`, React `^19.0.0`, tanpa dependency baru).
  - **Custom Select migration:** 19 controls / 11 routes dimigrasikan ke `frontend/components/select.tsx` (36px trigger, radius/ring, token `popover` dark/light, hover/focus, check selected, disabled option, keyboard Arrow/Enter/Space/Escape, click-outside, viewport-aware placement). Native select scan = 0.
  - **Authenticated Chromium QA PASS:** 19 controls / 11 routes satu per satu (termasuk `/telegram-actions/[id]` dengan fixture disposable), desktop 1440x900 + tablet 768x1024 + mobile 390x844, dark/light, keyboard/Escape/click-outside/ARIA — semua PASS.
  - **Analytics timezone FIXED / VERIFIED:** `_get_retention_data` memakai snapshot `datetime.now(timezone.utc)` + `_as_aware_utc`; `GET /api/v1/analytics/overview` **200** pada disposable PostgreSQL berisi transaksi `user_id` (`timestamptz` terkonfirmasi). Regresi baru `test_analytics_retention_timezone.py` 5 PASS (2 gagal pada kode lama).
  - **Frontend auth/data error coupling FIXED / VERIFIED:** `/analytics` (+ defect identik `/bots`, `/audit-logs`) hanya redirect `/login` untuk kegagalan auth; kegagalan data → `errorBox` + retry, tetap di route. CASE A healthy PASS; CASE B forced-500 tetap di `/analytics` dengan sesi valid PASS.
  - Validasi: backend **1178 passed / 16 gated skips**; alembic single head `f3a7c9e1b5d2` + check clean; frontend `eslint` / `tsc --noEmit` / `next build` PASS (29 route).
  - **Production verification & deployment TIDAK diklaim**; tidak ada live Telegram; tidak ada secret yang dibaca.
  - **Final fidelity pass = perbandingan terukur dua aplikasi yang benar-benar berjalan** (bukan membaca source saja). Headless Chrome sungguhan dijalankan lewat CDP memakai Node built-in (tanpa menambah dependency apa pun ke project), membuka AdminCN `localhost:3100` dan VIRALINMAS `localhost:3000` (ter-autentikasi owner sintetis, DB disposable), lalu membandingkan **computed style + geometry elemen yang sama** di kedua aplikasi: radius, surface, border/ring shadow, padding kartu, density tabel, badge, tombol, input, lebar sidebar, tinggi topbar, tinggi baris nav, label grup nav, dan type scale — pada dark **dan** light. Harness dijalankan di luar repo dan sudah dihapus setelah selesai.
  - **Fidelity diambil dari source AdminCN, bukan dari screenshot.** `reference/frontend/admincn` dipelajari langsung (`src/app/globals.css` token layer, `components/ui/button|card|table|badge`, layout Header/Sidebar, benchmark halaman `/dashboard/orders`) dan **AdminCN dijalankan lokal di `localhost:3100`** (665 paket; `reference/` tetap gitignored) sehingga bisa dibandingkan berdampingan dengan VIRALINMAS di `localhost:3000`.
  - **Token & geometri diadopsi 1:1 dari AdminCN**: `--radius: 0.625rem` dengan skala `×0.6 / ×0.8 / ×1.4` identik, control height `2.25rem` (= `h-9` default tombol/input AdminCN), badge kotak kompak untuk tabel dense, tabel flush ke tepi kartu (perilaku `py-0` AdminCN), sidebar `16rem` + rail collapse `3rem` (`--sidebar-width-icon`), topbar sticky dengan satu bottom border, KPI tile memakai surface kartu statistik AdminCN. Palet tetap brand VIRALINMAS.
  - **`frontend/app/globals.css` di-rewrite menyeluruh** (≈3.8k baris berubah) di atas vocabulary kelas yang sudah dipakai 29 route: shell, sidebar/topbar, kartu, tabel, form, tombol, badge, dropdown, empty/loading/error, chart, login.
  - **App shell** (Phase 1): sidebar flush setinggi layar dengan border kanan, grup nav uppercase + chevron, active state pill, topbar sticky dengan breadcrumb `section / halaman`, page body ber-`max-width`; sidebar menjadi drawer off-canvas di ≤800px (backdrop, Escape, scroll-lock, tutup otomatis saat navigasi).
  - **Seluruh primitive bersama di-redesign** sehingga berlaku ke seluruh route sekaligus: kartu + `cardHeader`, stat/KPI card dengan `--tone`, row `moduleRow`/`moduleList`, tabel (`.transactionTable` + `.dataTable` sebagai satu kontrak), form (`adminForm`), hierarki tombol (primary/secondary/danger/small), pill status 8 varian + `statusDot`/`healthDot`, badge, `errorBox`/`successBox`/`warningBox`/`infoBox`, `emptyState`, `loadingInline` + spinner, segmented control, `chartBox`, page header.
  - **Defect nyata yang ditemukan dan diperbaiki:** (1) primitive menyimpan warna dark-only (`input` `#0f172a`, teks `#f8fafc`) sehingga **light theme rusak** — sekarang token/`color-mix` per tema; (2) `app/analytics/page.tsx` memakai ±15 kelas Tailwind yang tidak pernah didefinisikan (selector periode tidak ter-style) — diganti `segmented` + `chartBox` + `cardSubsection`; (3) `components/health-card.tsx` memakai kelas tak terdefinisi (`cardHeader`, `healthGrid`, `label`) — dibangun primitive-nya; (4) `.eyebrow` (95 pemakaian) dan `.menuBadge.*` hardcoded sehingga kontras light theme rendah — di-token-kan; (5) `.emptyState` terdefinisi dua kali; (6) alias token `--sidebar-surface`/`--status-*` di `:root` selalu resolve ke palette dark — sekarang direstate per tema.
  - **Login** di-redesign penuh (brand mark VIRALINMAS, gradient backdrop, label terasosiasi `htmlFor`/`id`, error `role="alert"`, spinner, `autoFocus`); alur auth tidak berubah.
  - **Benchmark orders**: `/payment` (daftar transaksi) diubah ke pola tabel AdminCN `/dashboard/orders` — page header, toolbar, kolom, status badge, action, density, dan footer pagination. **Tidak ada search/filter palsu**: backend belum menyediakannya, jadi tidak ada control demo demi kemiripan screenshot.
  - **App shell**: topbar memakai profil bergaya AdminCN (avatar + nama + menu trigger), bukan avatar polos. Menu tetap menu VIRALINMAS dengan RBAC existing (owner-only section tetap disembunyikan untuk role lain).
  - **Defect light theme diperbaiki**: surface `<body>` sebelumnya tetap dark saat theme light (terlihat pada overscroll/area belakang shell); sekarang mengikuti theme.
  - **Runtime source tetap frontend VIRALINMAS**; `package.json`/`package-lock.json` tidak berubah, **Next.js tidak di-upgrade** (tetap `^15.2.0`, React `^19.0.0`), tidak ada dependency baru di runtime VIRALINMAS (Tailwind/shadcn **tidak** diadopsi — lihat catatan deviasi di bawah).
  - **Hasil paritas terukur (setelah perbaikan di pass final):** sidebar 256px (`--sidebar-width: 16rem`) + surface `--sidebar`; baris nav **32px / radius 8px / gap 8px / 14px / weight 500**; label grup nav **12px / 500 / uppercase / letter-spacing 0.6px / foreground 50%** (identik); topbar **57px**, sticky, permukaan kartu, satu bottom border 1px; kartu **radius 14px + padding 24px** dengan signature shadow identik (`0 0 0 1px` foreground 10% + `0 1px 2px rgba(0,0,0,.05)`) di dark maupun light; header tabel **14px/500** muted dengan padding `0 8px 0 16px` dan tanpa uppercase; sel tabel kini **8px vertikal** (sebelumnya 10px); badge **12px / padding 2px 6px / radius 6px / 500**; tombol & input **36px / radius 8px / 14px**; judul kartu **18px / 600 / 28px** (sebelumnya 16px/500); label KPI **18px / 600 / foreground** dengan nilai 24px/600 dan caption 12px muted (sebelumnya label 14px muted) — kini mengikuti grammar statistic card AdminCN; light theme: surface body & kartu putih, ring identik.
  - **Verifikasi perilaku di pass final** (bukan hanya tampilan): login lewat form asli → redirect `/`; 7 route ter-autentikasi render di path yang benar (`/`, `/payment`, `/payment/package-management`, `/bots`, `/admins`, `/payment/transactions/1`) tanpa error UI; **tanpa horizontal overflow** di 1440x900, 768x1024, dan 390x844 (`scrollWidth == clientWidth`, 0 elemen melebar); drawer mobile terbuka (transform → 0) lalu **tertutup otomatis saat navigasi** (`/bot-blocklist`); kontrol theme di UI benar-benar mengganti tema (`themeDark` → `themeLight` lewat opsi "Light"); console bersih di semua route kecuali rantai error analytics yang sudah diketahui.
  - **TEMUAN P2 (sudah diperbaiki di batch analytics `c4052e0`, riwayat):** `/analytics` tidak bisa dibuka pada DB berisi data karena `Promise.all([getMe(), getAnalyticsOverview(period)])` + `router.replace("/login")` pada kegagalan apa pun. Backend timezone + error handling analytics sudah dipilah (error state, tanpa redirect).
  - **Deviasi yang dilaporkan jujur:** task meminta component layer reusable (AppSidebar/Card/DataTable/dst.). Batch ini **tidak** membuat layer komponen baru; yang dilakukan adalah rewrite design system pada vocabulary kelas existing yang sudah dipakai seluruh 29 route. Alasan: 29 route sudah terdekomposisi dari primitive bersama, sedangkan migrasi ke komponen React baru berarti menyentuh markup + logic di seluruh halaman pada batch visual — kontrak harus tetap beku. Bila owner menginginkan component layer eksplisit, itu batch tersendiri.
  - **Backend/API contract frozen**: tidak ada file backend/test yang berubah; semua route URL, `lib/api` call, auth/session, redirect, logout, dan aturan RBAC nav dipertahankan persis.
  - Validasi: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (30 route, static 27/27) dan daftar route identik dengan sebelum batch; scan branding AdminCN/ThemeWagon/shadcnstudio = 0; scan runtime import dari `reference/` = 0; scan `TODO/FIXME/HACK/XXX` = 0.
  - Verifikasi visual: halaman login nyata (desktop, dark) + galeri primitive lengkap di kedua tema (dark & light) dirender memakai stylesheet produksi pada dev server yang sama.
  - **Authenticated visual QA PASS (synthetic owner, disposable PostgreSQL):** backend disposable sendiri (`APP_ENV=test`, PostgreSQL 16.15 di `127.0.0.1:55450`, `viralinmas_qa`), OWNER sintetis `qa-visual-owner` yang dibuat agent, data representatif dari `scripts/seed_payment_dev` (8 user, 5 paket, 8 transaksi, 6 entitlement, 2 manual claim) + `scripts.seed_product_catalog`. **Tidak ada secret owner yang dibaca** (`.env` tidak disentuh), tidak ada production.
  - Hasil QA: **semua 23 route statis + 5 route dinamis** ditemukan dan diuji; 23 route statis HTTP 200; sweep ter-autentikasi bersih tanpa error UI, tanpa `unhandledrejection`/`onerror`, tanpa request gagal tak terduga, dan tanpa horizontal overflow di seluruh route yang diuji (dashboard, analytics, bots, admins, audit-logs, bot-blocklist, telegram-actions, seluruh `/payment/*`, detail transaksi/paket/user/claim). Tidak ada halaman ter-autentikasi yang crash atau menampilkan error boundary.
  - Dark **dan** light theme diverifikasi di halaman nyata (bukan hanya galeri): dashboard, tabel paket + form, dan detail transaksi; bug primitive dark-only dari batch sebelumnya **tidak muncul lagi** di halaman ter-autentikasi. Layout mobile (breakpoint ≤800px, terukur pada viewport 562x687) menampilkan drawer off-canvas dengan benar (backdrop, tombol tutup, nav bergrup, logout), dan navigasi dari drawer berpindah halaman; close-on-navigate ada di source (`setMobileNavOpen(false)` pada effect pathname).
  - Re-validasi: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (**29 route**, 23 statis + 6 dinamis); scan branding AdminCN/ThemeWagon/shadcnstudio = 0; scan runtime import `reference/` = 0; scan `TODO/FIXME/HACK/XXX` = 0; scan pola secret = 0. **Tidak ada file source aplikasi yang diubah pada batch QA ini** (hanya docs).
  - **TEMUAN BACKEND P1 (sudah diperbaiki di `c4052e0`, riwayat):** `GET /api/v1/analytics/overview?period=monthly` mengembalikan **HTTP 500** begitu ada transaksi dengan `user_id` terisi — `_get_retention_data` membandingkan batas bulan naive dengan `transactions.created_at` timestamptz (aware) → `TypeError`. Sudah di-fix (aware-UTC snapshot + `_as_aware_utc`) dan terverifikasi 200 di disposable PostgreSQL.

## BELUM

- **Production verification/deployment** — tetap NOT VERIFIED / NOT DEPLOYED (checkpoint manusia terpisah; preflight + backup + migration review).
- **Real cloud off-server connector (OPS-005 live)** — hanya foundation FilesystemBackupProvider; PRD 8.4 mewajibkan salinan off-server sebelum production.
- **Production backup scheduler/cron rollout** — deployment terpisah.
- **Production auth redesign (AUTH-003..010)** — production phase.
- **MON-010 remote destructive controls** — DEFERRED by design.
- **Frontend monitoring page** — deferred; `/operations/*` sudah read-only dan siap dikonsumsi Monitor Bot.
- **Sisa suite PostgreSQL gated** yang belum dijalankan di mesin ini (DB disposable belum diprovision): B03E, B03F, B04H, B05, B06, B07, B11 staging, B14.
  B09B sudah ditutup. Jangan provisioning stack asing hanya untuk menghapus skip.
- **Perluasan storefront (PUB-005 pricing, PUB-008 demo), commerce/customer portal (COM-\*), rental/fleet (RENT-\*), source sale (SRC-\*), Media Bot (MEDIA-\*)** — future scope sesuai PRD.
- **Media/Menfess (MEDIA-\*, MEN-\*)** — **PAUSED / menunggu update owner**; tidak ada pekerjaan aktif di domain ini.

## DONE (LANJUTAN 2)

- **P01 — PUBLIC STOREFRONT / COMMERCE FOUNDATION** — DONE / MERGED / STABLE ON MAIN @ `ef0c0c9` (PUBLIC `/`, `/products`, `/products/[slug]` vs AUTH `/login` vs ADMIN `/admin/*` + redirect legacy; `GET /api/v1/catalog/products`; Control Plane stabil).

## DONE (LANJUTAN 3)

- **P02 — COMMERCE CATALOG MANAGEMENT V1** — DONE / MERGED / STABLE ON MAIN @ `3f96254` (admin API/UI katalog dengan RBAC+audit; COM-002..COM-005 DONE / LOCAL VERIFIED).
- **P03 — CUSTOMER CORE V1** — DONE / MERGED / STABLE ON MAIN @ `0eaddbf` (domain `customers` Telegram-native terpisah; migration `1ba8446c8519`; read service + admin API/UI; COM-001 DONE / LOCAL VERIFIED).

## PROSES

- **P04 — COMMERCE ORDER / ORDERITEM FOUNDATION V1** — IMPLEMENTED / OWNER REVIEW PENDING (branch `feat/commerce-order-v1`, base `0eaddbf`; quote-based, tanpa gateway/checkout/login/subscription):
  - **Route architecture:** PUBLIC `/`, `/products`, `/products/[slug]`; AUTH `/login`; ADMIN `/admin` + 25 sub-route (dashboard, analytics, bots, payment/*, telegram-actions, dst.); redirect legacy eksplisit di `next.config.ts` (`/payment/*`, `/analytics`, `/bots`, `/admins`, `/audit-logs`, `/bot-blocklist`, `/telegram-actions/*` → `/admin/...` dengan query preserved; `/store/payment-bot` → `/products/payment-bot`).
  - **Public shell baru** (`components/public-shell.tsx`): brand header, nav Beranda/Produk + link Portal Admin terpisah, mobile hamburger, footer — tanpa sidebar/topbar admin. Home: hero, produk data-driven, explainer Rental vs Source, alur pemesanan, tanpa klaim unsupported (tanpa statistik/testimoni/uptime palsu).
  - **Backend:** `GET /api/v1/catalog/products` (ringkasan aktif, order deterministik by id, tanpa auth, tanpa field privat) + reuse penuh model Product/ProductPlan/Capability/PlanCapability/ProductOffer; tanpa migration; tanpa domain duplikat; tanpa checkout/payment/customer.
  - **Login/auth:** post-login → `/admin`; `/login` terautentikasi → `/admin`; `/admin` anonim → `/login`; `/` publik tidak pernah redirect paksa.
  - **Validasi:** backend 1185 passed / 16 skipped (7 tes katalog baru); frontend eslint/tsc/build PASS (30 route: publik 3 + admin 26 + login + stub); stale-route scan 0; browser QA 38/39 assertions PASS (1 sisa = console-401 anonim yang expected pada halaman auth-guarded).
  - **Dilaporkan ke owner (tidak dihapus diam-diam):** `frontend/app/store/payment-bot/page.module.css` yatim setelah halaman menjadi redirect stub — aman dihapus bila owner setuju.
  - **Admin catalog API** (`/api/v1/catalog/manage`, tanpa migration): product/plan/capability/offer CRUD + lifecycle activate/deactivate (tanpa hard delete); identifier stabil immutable (slug/code/key); konflik unik → 409 deterministik; parent invalid → 404; enum/duration tervalidasi; assignment idempotent.
  - **RBAC:** OWNER full mutasi; ADMIN read (GET) + mutasi 403; anonim 401.
  - **Audit:** semua mutasi mencatat actor + target + action (`catalog.product/plan/capability/plan_capability/offer.*`).
  - **Public safety:** deactivate menyembunyikan dari list/detail publik; reactivate mengembalikan; kontrak publik read-only tak berubah.
  - **Frontend:** `/admin/products` (list + create + lifecycle, ADMIN read-only), `/admin/products/[slug]` (info/plans/offers/assignments + safe edit), `/admin/plans` (registry capability global + assign tool + overview plans); seksi nav "Katalog & Commerce"; tanpa tombol palsu.
  - **Payment provider (dokumen saja):** GoPay/GoPay Merchant kandidat produksi (bila API programmatik tersedia), KlikQRIS kandidat sandbox; adapter wajib provider-neutral; integrasi DILARANG (COM-007 PLANNED, COM-008 BLOCKED).
  - **Validasi:** backend 1199 passed / 16 skipped (14 tes manage baru); PG proof 26/26 (constraints, enum, FK, lifecycle, audit); frontend eslint/tsc/build PASS (33 route); browser QA OWNER+ADMIN 22/22 (CRUD UI, lifecycle→publik, 403, mobile, tanpa overflow/error).
  - **Dilaporkan ke owner:** tidak ada file yang dihapus di P02.
  - **Customer domain** (`customers`, bukan `users` Payment Bot): id surrogate + `telegram_user_id` BigInteger unik sebagai identitas stabil; username snapshot nullable; email opsional; tanpa password/token/secret; timestamptz per konvensi.
  - **Migration** `1ba8446c8519` (single head; downgrade terisolasi aman; `alembic check` clean; mengikuti konvensi unique-index 019c24190698).
  - **Read service + admin API** (`GET /api/v1/customers`, `GET /api/v1/customers/{id}`): OWNER/ADMIN read, anonim 401, unknown id 404, tanpa field privat; tanpa endpoint create/update/delete HTTP.
  - **Frontend:** `/admin/customers` (list + status + detail link) dan `/admin/customers/[id]` (identitas, status, metadata; tanpa fake Order/Payment/Subscription); nav "Katalog & Commerce" + Customers; tanpa tombol mutasi.
  - **Validasi:** backend 1213 passed / 16 skipped (14 tes customer baru); PG proof 16/16 (bigint, unique, tz, RBAC, audit-free reads); frontend eslint/tsc/build PASS (35 route); browser QA OWNER+ADMIN+anonim 15/15 (desktop + mobile, tanpa overflow/error).
  - **Dilaporkan ke owner:** tidak ada file yang dihapus di P03.
  - **Order domain** (`commerce_orders` + `commerce_order_items`, bukan `users`/`transactions` Payment Bot): reference stabil `ORD-*` server-side; FK ke Customer + Product/Plan/Offer; snapshot nama/slug/tipe immutable; tanpa field harga publik.
  - **Money:** integer IDR saja (BigInteger, CHECK positif + batas wajar); semua total dihitung server-side; subtotal == total (tanpa diskon/pajak/fee); tanpa float.
  - **State machine:** DRAFT → AWAITING_PAYMENT → (CANCELLED) ; DRAFT → CANCELLED; tanpa endpoint PAID manual; tanpa PATCH status arbitrer; transisi invalid → 409; submit/cancel berulang idempotent tanpa audit duplikat.
  - **Idempotency:** request_id unik; replay sama → order sama (flag replayed); replay beda → 409; pola IntegrityError-fallback ala manual-claim; race konkuren 2-thread → tepat 1 order.
  - **Migration** `267bc76815de` (single head; check clean; downgrade terisolasi aman; mengikuti konvensi unique-index).
  - **Admin API** (`/commerce/orders`): list (+filter customer/status), detail, create, submit, cancel; OWNER mutasi / ADMIN read+403 / anonim 401.
  - **Frontend:** `/admin/orders` (filter + create quote dengan label "nominal quote" eksplisit) dan `/admin/orders/[id]` (snapshot, Submit/Cancel sesuai state, tanpa Mark Paid); nav Orders; customer detail link ke filter order.
  - **Validasi:** backend 1226 passed / 16 skipped (13 tes order baru); PG proof 14/14 (atomicity, idempotency+race, snapshot, constraints); frontend eslint/tsc/build PASS (37 route); browser QA OWNER+ADMIN 28/28.
  - **Dilaporkan ke owner:** tidak ada file yang dihapus di P04.

- **P04 / COM-006 — COMMERCE ORDER FOUNDATION V1** — DONE / MERGED / STABLE ON MAIN @ `516532a`.
- **P05 / COM-007 — COMMERCE PAYMENT ABSTRACTION V1** — DONE / MERGED / STABLE ON MAIN @ `d9cfd49`: provider-neutral model/service/registry, `PAY-*`, amount/currency copied server-side, max satu ACTIVE payment/order, read-only admin API/UI, payment history, tanpa PAID/manual mutation/webhook/gateway nyata. Unit/API proof 16 PASS; targeted PostgreSQL proof 1 PASS (concurrency) + migration/constraint/catalog proof PASS di disposable PG 18.4 trust-auth `127.0.0.1:55451` (existing cluster 5432 untouched, tanpa credential); browser QA 73/73 + empty-state/console clean (OWNER/ADMIN/anonim, 1440x900 + 390x844); full backend 1242 passed / 17 skipped; frontend lint/tsc/build PASS (34 route). COM-008 BLOCKED; COM-009 PLANNED.
- **COM-008 — Payment gateway adapter** — BLOCKED; tidak ada provider/gateway nyata terintegrasi.
- **COM-009 — Webhook signature/idempotency** — PLANNED; tidak ada webhook di P05.
- **P06 / PUB-008 — PUBLIC DEMO MODE V1** — DONE / MERGED / STABLE ON MAIN @ `330ce3b` (branch `feat/public-demo-mode-v1`, base `6316626`): route publik `/demo` frontend-only dengan synthetic typed fixture (`frontend/lib/demo-fixture.ts`), stat cards + tabel transaksi dummy + paket dummy, filter status local-UI-only; nav/footer Demo + CTA payment-bot → `/demo` (Telegram order CTA utuh); tanpa admin API call, mutation, login, DB write, Telegram, gateway, secret. Regression `test_public_demo_boundary.py` 4 PASS; full backend 1246 passed / 17 skipped; frontend lint/tsc/build PASS (35 route); browser QA 25/25 (`/demo` + `/products/payment-bot`, 1440x900 + 390x844, tanpa overflow/error). PUB-005 tetap BLOCKED; COM-008 BLOCKED; COM-009 PLANNED.
- **P07 / PUB-006 + PUB-007 — PUBLIC OFFER PRESENTATION V1** — DONE / MERGED / STABLE ON MAIN @ `92f3cae` (branch `feat/public-offer-presentation-v1`, base `330ce3b`): hierarchy PRODUCT → PLAN → OFFER diperjelas di product detail (section explainer Rental vs Beli Source + label selector "opsi pembelian/akses, bukan plan"); reuse kontrak `offer_type` rental/source + `duration_days` kondisional; tanpa harga/licensing karangan, tanpa checkout, tanpa PUB-005 pricing. Regression `test_public_offer_presentation.py` 5 PASS; full backend 1251 passed / 17 skipped; frontend lint/tsc/build PASS (35 route); browser QA 23/23 (`/products/payment-bot` + `/demo`, 1440x900 + 390x844, tanpa overflow/error).
- **P08 / PUB-009 + PUB-010 — PUBLIC DOCS + FAQ V1** — DONE / MERGED / STABLE ON MAIN @ `cac2880` (branch `feat/public-docs-faq-v1`, base `92f3cae`): route publik `/docs` (6 section: mulai, katalog Product → Plan → Capability → Offer, Rental vs Source sebagai opsi, demo simulasi, cara memesan via Telegram, link terkait) + `/faq` (6 kategori: Umum, Produk & Plan, Rental, Beli Source, Demo, Pemesanan; hal belum final dijawab "dikonfirmasi admin"); nav/footer Docs + FAQ; link "Lihat FAQ lengkap" di product page; tanpa harga/licensing/SLA/refund/legal karangan, tanpa admin API/internal endpoint/secret. Regression `test_public_docs_faq_boundary.py` 8 PASS; full backend 1259 passed / 17 skipped; frontend lint/tsc/build PASS (37 route); browser QA 35/35 (`/docs` + `/faq` + `/products/payment-bot` + `/demo`, 1440x900 + 390x844, tanpa overflow/error). PUB-005 tetap BLOCKED; PUB-011 PLANNED.
- **P09 / PUB-012 — PUBLIC RESPONSIVE CLOSEOUT** — DONE / LOCAL VERIFIED (P09) (branch `qa/public-responsive-closeout`): QA-only closeout; no source changes required. Public routes `/`, `/products`, `/products/payment-bot`, `/demo`, `/docs`, `/faq` verified without page-level horizontal overflow (1440x900, 768x1024, 390x844, 360x800); mobile nav PASS; legacy `/store/payment-bot` redirect PASS; zero unexpected console/runtime errors; backend 1259 passed / 17 skipped; frontend lint/tsc/build PASS. Production NOT DEPLOYED / NOT VERIFIED.

## NEXT

- RENT-003 version/release tracking, RENT-004 isolated provisioning, RENT-005 secure token intake, dan RENT-006 customer-safe configuration UI tetap **PLANNED / PAUSED BY OWNER PRIORITY**; jangan mencampur upgrade history ke RENT-002.
- PUB-005 pricing tetap menunggu keputusan owner.
- Boleh hapus `reference/frontend/admincn` beserta `node_modules`-nya bila tidak diperlukan lagi (folder tetap gitignored dan tidak pernah masuk Git).

## DEFERRED BACKLOG (NOT NEXT)

### PAY-022 — Broadcast Selective Parity Cleanup

- **Status:** DONE / LOCAL VERIFIED (P12). Prinsip selective parity di bawah tetap
  menjadi kontrak yang aktif.
- **Audience NEW Broadcast WEB:** hanya Semua User Bot (`all_users`) dan Semua User /
  Member VIP (`active_members`); audience legacy `pending` dan `package` ditolak untuk
  NEW broadcast (422) sejak P12.
- **Kompatibilitas historical (terbukti di disposable PostgreSQL):** historical
  broadcast jobs `pending`/`package` tetap readable/dispatchable, recipient snapshot
  lama tetap usable, tidak ada delete/rewrite historical data, dan tidak ada migration.
- **Explicitly Telegram-only (by design):** Channel / Grup Broadcast, Test ke Saya,
  dan premium/custom emoji capture tetap melalui Payment Telegram Bot. WEB tetap
  memiliki channel management sendiri; yang Telegram-only hanya tiga fitur tersebut.
- **Production-only gates tersisa:** production payment-provider/live callback
  verification (provider canonical belum dibuktikan), deployment, dan production
  migration verification.

## BOUNDARY

- Production: jangan sentuh tanpa izin owner; deployment adalah checkpoint terpisah.
- Telegram live: bukan gate rutin batch; hanya untuk contract kritis mendekati Web siap.
- Git mutation: owner-only; agent STOP sebelum commit/push.
- Skips gated PostgreSQL (16) tetap valid selama DB disposable domain-specific belum diprovision; jangan provisioning stack asing hanya untuk menghapus skip.
