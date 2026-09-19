# WEB Chat Context

Updated: 2026-09-20

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring, Monitor Bot internal.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch: `chore/payment-web-development-closeout` (base `b20f628`; P12 / PAY-022 DONE / MERGED / STABLE ON MAIN @ `b20f628`). Payment reference: `payment-bot` main @ `93281f3`.

## SOURCE OF TRUTH

1. Git/repo aktual (`git status`, branch, log).
2. `docs/CURRENT_TASK.md`.
3. `docs/prd/VIRALINMAS_MASTER_PRD.md`, `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`, `docs/architecture/ARCHITECTURE.md`, `docs/project/DECISIONS.md`.

File ini hanya continuity; bila beda dengan source di atas, source terbaru yang benar.

## DONE

- **P13 — PAYMENT WEB FINAL DEVELOPMENT CLOSEOUT** — DONE / LOCAL VERIFIED (branch `chore/payment-web-development-closeout`, base `b20f628`):
  - **PAYMENT WEB DEVELOPMENT: COMPLETE / LOCAL VERIFIED.** Hanya scope Payment WEB + hygiene yang ditutup; roadmap non-Payment tetap pada status canonical (RENT-003..006 PLANNED / PAUSED BY OWNER PRIORITY; Media/Menfess PAUSED; PUB-005/COM-008/009 tetap menunggu keputusan owner).
  - Stale-head audit: current-head assertions di `test_operations_postgres.py`, `test_monitor_bot_postgres.py`, `test_backup_postgres.py` kini derive head dari Alembic metadata (future-head-rot-proof); referensi historis (`Revises:` di `1ba8446c8519`, fixture SQLite `test_monitor_bot.py`, changelog, konstanta `B09B_REVISION`) dipertahankan. `docs/architecture/DATABASE.md` direkonsiliasi: development head `1e2f3a4b5c6d` dengan tegasan graph/source head ≠ production revision (production NOT VERIFIED); broadcast NEW WRITE CONTRACT vs LEGACY READ COMPATIBILITY dipisah eksplisit.
  - Disposable PG 18.4 proof: fresh upgrade → single head `1e2f3a4b5c6d`, `alembic check` clean, model import smoke OK; dedicated clusters A–E (`:55446/:55432/:55443/:55442/:55444`) diprovisikan lokal (tanpa Docker, cluster owner :5432 tidak disentuh) dan dihapus setelah proof.
  - Gated PG suites: Operations 11 PASS; B03E 9; B04H 1; B05 2; B06 3; B07 15; B03F 16; B09B PG 27 + rehearsal 15; B11 42/43 (1 failed artifact Docker); B12 10; B14 13; Commerce PG 1. **Backup/restore PG BLOCKED** (butuh Docker container pg_restore; Docker tidak terinstal) — tidak diklaim PASS; B11 staging pack excluded (staging resources).
  - Full backend **1328 passed / 17 skipped** (identik baseline P12); frontend lint/tsc/build PASS (38 route).
  - Payment final static audit: NONE (tidak ada TODO/FIXME blocker, fake button, RBAC gap, hard-delete bypass, secret leak, migration/model drift).
  - Final automated browser smoke 39/39 PASS (Edge headless, stack QA isolated :8001/:3100 + DB disposable): OWNER desktop+mobile & ADMIN desktop+mobile; legacy label `Pending (legacy)` / `Package (legacy) #5` readable; OWNER-only routes di-redirect untuk ADMIN; 0 overflow; 0 console error tidak terduga.
  - Production tetap NOT DEPLOYED / NOT VERIFIED; NEXT PAYMENT PHASE: PRODUCTION PREPARATION / OWNER AUTHORIZATION REQUIRED.

- **P12 / PAY-022 — PAYMENT WEB FINALIZATION / LATEST PAYMENT PARITY V2** — DONE / MERGED / STABLE ON MAIN @ `b20f628` (branch `feat/payment-web-finalization-v2`, base `656ec75`):
  - PAY-022 write/read contract split: NEW broadcast hanya `all_users` / `active_members`; legacy `pending`/`package` ditolak (422) untuk NEW plan; historical job tetap readable/dispatchable + recipient snapshot usable tanpa rewrite; **tanpa migration** (head tetap `1e2f3a4b5c6d`).
  - Disposable PostgreSQL 18.4 `127.0.0.1:55480` / `viralinmas_pay022_test` proof PASS: fresh upgrade → single head, `alembic check` clean, PAY-022 12 checks end-to-end PASS, B09B PG **27 PASS**; cluster dihapus setelah proof.
  - Tests: PAY-022 31 PASS; parity 32; hardening 31; recovery 19; full backend **1328 passed / 17 skipped**. Frontend lint/tsc/build PASS.
  - Browser QA OWNER/ADMIN × 1440x900 / 768x1024 / 390x844 **6/6 PASS** pada isolated production build: hanya audience baru selectable, label legacy readable, plan submit + legacy dispatch sukses, RBAC respected, tanpa overflow/error tak terduga.
  - Recovery audit Payment `93281f3`: fix `cursor` bug `recovery_service.py` milik payment-bot; WEB tidak terdampak; tidak ada source change WEB; tidak ada Telegram recovery scan yang disalin ke WEB.
  - Telegram-only by design: Channel/Grup broadcast, Test ke Saya, premium/custom emoji capture. WEB tetap punya channel management sendiri.
  - Payment WEB: DEVELOPMENT FINALIZABLE / LOCAL VERIFIED. Production-only gates: production payment-provider/live callback verification (provider canonical belum dibuktikan), deployment, production migration verification. Production NOT DEPLOYED / NOT VERIFIED.

- **P11 / RENT-002 — BOTINSTANCE CONTROL PLANE V1** — DONE / MERGED / STABLE ON MAIN @ `656ec75`:
  - Customer/internal control-plane identity dengan immutable key, Definition + optional matching Release, active/inactive lifecycle, FK `RESTRICT`, tanpa hard delete/runtime/provisioning/token/secret/Subscription.
  - OWNER create/lifecycle + audit; ADMIN read-only; anonim deny. UI `/admin/bot-instances` + detail dan nav minimal; lifecycle endpoint/frontend contract sudah selaras.
  - Targeted 21 PASS; full backend 1294 passed / 17 skipped; frontend eslint/tsc/build PASS.
  - Disposable PostgreSQL 18 `127.0.0.1:55452` proof PASS: fresh migration, single head `1e2f3a4b5c6d`, check clean, downgrade/re-upgrade, constraints/FK/delete/lifecycle/audit/boundary; cluster dibersihkan.
  - Browser QA OWNER/ADMIN PASS pada desktop/tablet/mobile tanpa horizontal overflow; production NOT TOUCHED.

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

- Payment Web control-plane milestone besar sudah selesai / merged / stabil di main.
- Phase 2A ops foundation selesai / merged (`36eea63`).
- Phase 2B backup + restore foundation selesai / merged (`b6498f3` + `00d1afd`).
- Phase 2C operations/monitoring (OPS-007..010) selesai / merged / stabil di main (`672cc50` + `d46ca8f`).
- Monitor Bot V1 (MON-001..MON-009) selesai / merged / stabil di main (`5753b9e`). MON-010 DEFERRED.
- **WEB MILESTONE CLOSEOUT selesai pada level development dan sudah STABLE ON MAIN** (`aee44c0` + `8884908`): full backend 1173 passed / 16 gated skips / 0 failed; Alembic single head `f3a7c9e1b5d2` + `alembic check` clean; PostgreSQL disposable proofs PASS; frontend eslint/tsc/build PASS. Production tetap NOT VERIFIED / NOT DEPLOYED.
- **Gated B09B diremediasi**: head di-resolve dari metadata migrasi Alembic; migration rehearsal 15 PASS, B09B PG 27 PASS, guard unit 184 PASS. Downgrade lintas revisi tidak atomik — guard hanya melindungi step-nya sendiri.
- **ADMINCN FIDELITY REDESIGN + CUSTOM SELECT + ANALYTICS BLOCKER — DONE / MERGED / STABLE ON MAIN** (`5b7cc37` + `c4052e0`):
  - Redesign visual control plane (token AdminCN, dark/light, 29 route); `package.json` tidak berubah, tanpa dependency baru.
  - Custom Select `frontend/components/select.tsx`: 19 controls / 11 routes, native select scan = 0; Chromium QA PASS (desktop/tablet/mobile, keyboard/ARIA).
  - Analytics timezone FIXED: retention aware-UTC; `/analytics/overview` 200 di disposable PG berisi transaksi `user_id`; regresi baru 5 PASS.
  - Auth/data error coupling FIXED di `/analytics`, `/bots`, `/audit-logs` (hanya auth failure yang redirect `/login`; CASE A/B PASS).
  - Validasi: backend 1178 passed / 16 skipped; frontend eslint/tsc/build PASS (29 route).

## PROSES

- **P04 / COM-006 — COMMERCE ORDER FOUNDATION V1** — DONE / MERGED / STABLE ON MAIN @ `516532a`.
- **P05 / COM-007 — COMMERCE PAYMENT ABSTRACTION V1** — DONE / MERGED / STABLE ON MAIN @ `d9cfd49`: provider-neutral model/service/registry, migration `a41f8c2d7e90`, read-only API/UI, payment history; tanpa gateway nyata, webhook, public checkout, atau Mark Paid. Targeted PG proof + migration/constraint/catalog proof PASS (disposable PG 18.4 trust-auth, existing 5432 untouched); browser QA 73/73 + empty-state/console clean; full backend 1242/17; frontend lint/tsc/build PASS (34 route). COM-008 BLOCKED; COM-009 PLANNED.
- **P06 / PUB-008 — PUBLIC DEMO MODE V1** — DONE / MERGED / STABLE ON MAIN @ `330ce3b`: `/demo` frontend-only synthetic (stat cards + transaksi + paket dummy, filter local-UI-only); nav/footer Demo + CTA payment-bot; tanpa admin API/mutation/login/DB/Telegram/gateway/secret. Regression 4 PASS; full backend 1246/17; frontend lint/tsc/build PASS (35 route); browser QA 25/25. PUB-005 tetap BLOCKED.
- **P07 / PUB-006 + PUB-007 — PUBLIC OFFER PRESENTATION V1** — DONE / MERGED / STABLE ON MAIN @ `92f3cae`: hierarchy PRODUCT → PLAN → OFFER diperjelas (explainer Rental vs Source + label selector opsi); reuse `offer_type`/`duration_days`; tanpa harga/licensing karangan, tanpa checkout/PUB-005. Regression 5 PASS; full backend 1251/17; frontend lint/tsc/build PASS; browser QA 23/23.
- **P08 / PUB-009 + PUB-010 — PUBLIC DOCS + FAQ V1** — DONE / MERGED / STABLE ON MAIN @ `cac2880`: `/docs` + `/faq` statis publik (hierarchy, opsi, demo simulasi, order via Telegram); nav/footer + link FAQ product; tanpa klaim/policy karangan, tanpa admin API/secret. Regression 8 PASS; full backend 1259/17; frontend lint/tsc/build PASS (37 route); browser QA 35/35.
- **P09 / PUB-012 — PUBLIC RESPONSIVE CLOSEOUT** — DONE / LOCAL VERIFIED (P09): QA-only closeout; no source changes required. Public routes `/`, `/products`, `/products/payment-bot`, `/demo`, `/docs`, `/faq` verified without page-level horizontal overflow (1440x900, 768x1024, 390x844, 360x800); mobile nav PASS; legacy `/store/payment-bot` redirect PASS; zero unexpected console/runtime errors; backend 1259 passed / 17 skipped; frontend lint/tsc/build PASS. Production NOT DEPLOYED / NOT VERIFIED.

## BELUM

- Production verification/deployment: NOT VERIFIED / NOT DEPLOYED.
- Real cloud off-server connector (OPS-005 live) dan production backup scheduler/cron.
- Frontend monitoring page (deferred; `/operations/*` sudah read-only).
- Sisa suite PostgreSQL gated yang belum dijalankan di mesin ini (B03E/B03F/B04H/B05/B06/B07/B11 staging/B14); B09B sudah ditutup.
- Perluasan storefront (PUB-005 pricing, PUB-008 demo), commerce/customer portal, rental, source sale.
- **Media/Menfess (MEDIA-\*, MEN-\*) — PAUSED / menunggu update owner.**

## LAST CHECKPOINT

P13 / PAYMENT WEB DEVELOPMENT CLOSEOUT DONE / LOCAL VERIFIED pada branch `chore/payment-web-development-closeout` (base `b20f628`); P12 / PAY-022 DONE / MERGED / STABLE ON MAIN @ `b20f628`; Payment reference `payment-bot` main @ `93281f3`; **PAYMENT WEB DEVELOPMENT: COMPLETE / LOCAL VERIFIED**; production NOT DEPLOYED / NOT VERIFIED; NEXT PAYMENT PHASE: PRODUCTION PREPARATION / OWNER AUTHORIZATION REQUIRED.

## NEXT

- RENT-003 version/release tracking, RENT-004 provisioning, RENT-005 secure token intake, dan RENT-006 customer-safe config: **PLANNED / PAUSED BY OWNER PRIORITY**.
- PUB-005 pricing masih menunggu keputusan owner; SRC milestones tetap backlog.
- Production-only gates Payment WEB: production payment-provider/live callback verification, deployment, production migration verification.

## DEFERRED BACKLOG (NOT NEXT)

### PAY-022 — Broadcast Selective Parity Cleanup

- **Status:** DONE / MERGED / STABLE ON MAIN @ `b20f628` (P12). Prinsip selective parity tetap kontrak aktif.
- **NEW Broadcast WEB:** hanya `Semua User Bot` (`all_users`) dan `Semua User /
  Member VIP` (`active_members`). Audience legacy `pending` dan `package` ditolak
  (422) untuk NEW broadcast sejak P12.
- **Historical compatibility (terbukti di disposable PostgreSQL):** historical jobs
  `pending`/`package` tetap readable/dispatchable, recipient snapshot lama tetap
  usable; tidak ada delete/rewrite historical data dan tidak ada migration.
- **Tetap Telegram Bot-only (by design):** Channel / Grup Broadcast, Test ke Saya,
  dan premium/custom emoji capture. WEB tetap memiliki channel management sendiri;
  yang Telegram-only hanya tiga fitur tersebut, bukan seluruh channel management.
- **Production-only gates tersisa:** production payment-provider/live callback
  verification (provider canonical belum dibuktikan), deployment, dan production
  migration verification.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
- 16 skip gated PostgreSQL valid selama DB disposable domain-specific belum diprovision.
