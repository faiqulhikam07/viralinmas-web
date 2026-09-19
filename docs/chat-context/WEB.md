# WEB Chat Context

Updated: 2026-09-19

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring, Monitor Bot internal.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch: `feat/rental-bot-instance-v1` (base `f451887`; P10 / RENT-001 DONE / MERGED / STABLE ON MAIN @ `04268b2`).

## SOURCE OF TRUTH

1. Git/repo aktual (`git status`, branch, log).
2. `docs/CURRENT_TASK.md`.
3. `docs/prd/VIRALINMAS_MASTER_PRD.md`, `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`, `docs/architecture/ARCHITECTURE.md`, `docs/project/DECISIONS.md`.

File ini hanya continuity; bila beda dengan source di atas, source terbaru yang benar.

## DONE

- **P11 / RENT-002 — BOTINSTANCE CONTROL PLANE V1** — DONE / LOCAL VERIFIED:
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
- Perluasan storefront (PUB-005 pricing, PUB-008 demo), commerce/customer portal, rental, source sale, Media Bot, Menfess.

## LAST CHECKPOINT

P11 / RENT-002 sudah DONE / LOCAL VERIFIED pada branch `feat/rental-bot-instance-v1`; P10 / RENT-001 tetap MERGED / STABLE ON MAIN @ `04268b2`; production NOT DEPLOYED / NOT VERIFIED.

## NEXT

- RENT-003 version/release tracking PLANNED; RENT-004 provisioning, RENT-005 secure token intake, dan RENT-006 customer-safe config tetap batch terpisah.
- PUB-005 pricing masih menunggu keputusan owner; SRC milestones tetap backlog.

## DEFERRED BACKLOG (NOT NEXT)

### PAY-022 — Broadcast Selective Parity Cleanup

- **Status:** PLANNED / DEFERRED — PRE-PRODUCTION.
- **Timing:** sebelum WEB benar-benar dipakai production untuk Broadcast, atau bila
  owner membutuhkan Broadcast WEB aktif. Ini bukan NEXT implementation sekarang.
- **Prinsip:** **Selective parity, bukan full UI parity.** WEB tidak harus 100%
  menyalin Telegram Admin Bot; WEB hanya membawa fitur yang lebih tepat/nyaman
  sebagai control plane. Fitur Telegram-native boleh tetap hanya di Telegram Bot.
- **NEW Broadcast WEB:** hanya `Semua User Bot` dan `Semua User / Member VIP`.
  Audience legacy `pending` dan `package` tidak tersedia lagi untuk NEW broadcast
  setelah PAY-022 diimplementasikan.
- **Historical compatibility:** historical broadcast jobs `pending`/`package` tetap
  readable; jangan delete/rewrite historical data, destructive migration, atau
  merusak existing historical/planned jobs. Future write-contract menolak nilai lama
  untuk new plan, sedangkan historical read tetap menerimanya.
- **Tetap Telegram Bot-only:** Channel / Grup Broadcast dan Test ke Saya. Jangan
  membuat chat-target model/migration/worker WEB atau mapping Telegram OWNER ↔
  AdminUser hanya untuk parity ini.
- **Premium / Custom Emoji:** tetap Telegram-native; WEB tidak memerlukan input
  tg-emoji HTML/ID manual dan full premium emoji parity tidak diperlukan sekarang.
- Keputusan dapat dibuka kembali bila kebutuhan operasional berubah.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
- 16 skip gated PostgreSQL valid selama DB disposable domain-specific belum diprovision.
