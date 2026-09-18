# WEB Chat Context

Updated: 2026-09-18

## PURPOSE

Internal Web/control-plane VIRALINMAS: dashboard owner/admin, API, shared PostgreSQL schema, Telegram workers, backup, operational monitoring, Monitor Bot internal.

## WORK LOCATION

`C:\dev-vir\viralinmas-web`

Branch: `feat/customer-core-v1` (base `3f96254`; pekerjaan P03 belum di-commit; P02 sudah MERGED @ `3f96254`).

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
- **WEB MILESTONE CLOSEOUT selesai pada level development dan sudah STABLE ON MAIN** (`aee44c0` + `8884908`): full backend 1173 passed / 16 gated skips / 0 failed; Alembic single head `f3a7c9e1b5d2` + `alembic check` clean; PostgreSQL disposable proofs PASS; frontend eslint/tsc/build PASS. Production tetap NOT VERIFIED / NOT DEPLOYED.
- **Gated B09B diremediasi**: head di-resolve dari metadata migrasi Alembic; migration rehearsal 15 PASS, B09B PG 27 PASS, guard unit 184 PASS. Downgrade lintas revisi tidak atomik — guard hanya melindungi step-nya sendiri.
- **ADMINCN FIDELITY REDESIGN + CUSTOM SELECT + ANALYTICS BLOCKER — DONE / MERGED / STABLE ON MAIN** (`5b7cc37` + `c4052e0`):
  - Redesign visual control plane (token AdminCN, dark/light, 29 route); `package.json` tidak berubah, tanpa dependency baru.
  - Custom Select `frontend/components/select.tsx`: 19 controls / 11 routes, native select scan = 0; Chromium QA PASS (desktop/tablet/mobile, keyboard/ARIA).
  - Analytics timezone FIXED: retention aware-UTC; `/analytics/overview` 200 di disposable PG berisi transaksi `user_id`; regresi baru 5 PASS.
  - Auth/data error coupling FIXED di `/analytics`, `/bots`, `/audit-logs` (hanya auth failure yang redirect `/login`; CASE A/B PASS).
  - Validasi: backend 1178 passed / 16 skipped; frontend eslint/tsc/build PASS (29 route).

## PROSES

- **P03 — CUSTOMER CORE V1** — IMPLEMENTED / OWNER REVIEW PENDING: tabel/model `customers` terpisah dari Payment Bot `users` (`telegram_user_id` BigInteger unik sebagai identitas stabil; tanpa password/secret); migration `1ba8446c8519` single head + check clean; read service + admin API GET (OWNER/ADMIN read, anonim 401); UI `/admin/customers` + `/admin/customers/[id]` read-only + nav; tanpa login/checkout/order/payment. Validasi: backend 1213/16 (14 tes baru), PG proof 16/16, eslint/tsc/build PASS (35 route), browser QA 15/15.

## BELUM

- Production verification/deployment: NOT VERIFIED / NOT DEPLOYED.
- Real cloud off-server connector (OPS-005 live) dan production backup scheduler/cron.
- Frontend monitoring page (deferred; `/operations/*` sudah read-only).
- Sisa suite PostgreSQL gated yang belum dijalankan di mesin ini (B03E/B03F/B04H/B05/B06/B07/B11 staging/B14); B09B sudah ditutup.
- Perluasan storefront (PUB-005 pricing, PUB-008 demo), commerce/customer portal, rental, source sale, Media Bot, Menfess.

## LAST CHECKPOINT

P03 customer core implemented di branch (belum merge; P02 sudah MERGED @ `3f96254`); backend 1213/16 + PG proof 16/16; frontend 35 route build PASS; browser QA 15/15; production NOT DEPLOYED / NOT VERIFIED; tanpa Telegram live, tanpa production.

## NEXT

- **OWNER: review + merge P03** (`feat/customer-core-v1`). Lanjut roadmap: **COM-006 Order/OrderItem** (NEXT), PUB-005 pricing (menunggu keputusan owner), PUB-008 demo, RENT/SRC milestones.

## IMPORTANT BOUNDARIES

- Telegram live bukan gate rutin.
- Production/destructive action hanya dengan explicit owner approval.
- Git mutation oleh owner; agent STOP sebelum commit/push.
- 16 skip gated PostgreSQL valid selama DB disposable domain-specific belum diprovision.
