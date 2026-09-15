# Payment Bot -> Web Migration Parity

Status ini mengikuti `payment-bot` sebagai baseline final business logic.

## Selesai / tersedia

- Shared PostgreSQL model dan Alembic migration.
- Payment monitoring, users, packages, memberships, channels, settings.
- Telegram action/outbox dan membership worker.
- Broadcast template/job/worker.
- `main_caption` Payment Settings tersedia melalui API dan UI.
- Talent Payment Bot (`payment_bot_admins`) punya API/UI terpisah dari akun ADMIN website.
- Transaction decision Batch 1: readiness API, OWNER-only explicit `APPROVE`/`REJECT`, audited outbox, dan UI detail transaksi.
- Transaction decision Batch 2: worker/finalizer contract v2, exact transaction items, personal/static access, delivery checkpoint, approved/rejected finalization, promo finalization, expiry-aware entitlement, dan production safety gates. Development tetap non-live.
- Transaction recovery B03A/B: ambiguous retry guard dan recovery readiness selesai. B03C+D OWNER API/manual resolution DONE / LOCAL PASS (automated), 139 related tests passed; commit `d8f6383` sudah dalam `origin/main`. Endpoint menyimpan recovery + audit atomik dan tidak mengirim Telegram; DELIVERED memberi satu claim finalisasi tanpa resend. Detail: [audit B03C+D](../audits/BATCH_03CD_TRANSACTION_RECOVERY_AUDIT.md).
- B03E disposable PostgreSQL recovery harness DONE / LOCAL PASS pada commit `fcc4b2e`, sudah dalam `origin/main`: JSONB, SKIP LOCKED, retry cap, recovery safety/liveness PASS; 9 PG tests + 93 related regression passed (historical). Detail: [audit B03E](../audits/BATCH_03E_POSTGRES_RECOVERY_AUDIT.md).
- B03F Telegram staging-readiness dan controlled happy-path selesai pada level
  **STAGING PASS** menurut evidence owner yang tercatat: isolated staging DB/bot/
  recipient, one worker candidate, exit 0, message diterima, transaction/action/
  entitlement/audit state tervalidasi. Ini bukan production verification atau
  universal exactly-once proof. Detail: [audit B03F](../audits/BATCH_03F_TELEGRAM_STAGING_READINESS_AUDIT.md).
- B04-H backend promo lifecycle + reservation integrity: `is_active BOOLEAN NOT NULL DEFAULT TRUE`, owner lifecycle endpoint, AuditLog activate/deactivate, reservation idempotency, quota consistency, dan legacy promo-release hardening. Bukti lokal/non-production telah terbukti; migration `b04f1a2c3d4e_add_promo_lifecycle.py` berhasil dieksekusi pada disposable local real PostgreSQL. Ini adalah **LOCAL REAL POSTGRESQL PASS**, bukan production migration verification.
- B04 backend foundation sudah committed/pushed pada commit `1740bae` (`feat(payment): add promo management API foundation`).
- B04 frontend Promo Management sudah menyediakan OWNER list/create/edit/lifecycle,
  fixed/percent validation, inactive state, dan request-state guard. CORS
  PUT/PATCH, TypeScript, ESLint, serta Next.js build telah PASS; promo backend
  targeted **21 passed**.
- B05 Manual Sale / Manual Claim backend: OWNER-only create/redeem API, canonical
  `manual_owner` transaction + exact item snapshot, transaction decision outbox,
  finalizer/entitlement reuse, deterministic replay, atomic claim completion,
  audit, dan promo-safe. Local gates: 12 targeted, 248 payment regression, dan
  2 disposable PostgreSQL concurrency tests PASS. Frontend/browser/production
  belum diklaim.
- B06 Support Actions backend: OWNER-only reply/close/reopen memakai lifecycle
  existing `open/replied/closed`, row lock ticket, deterministic outbox
  idempotency, audit, exact user target, delivery checkpoint, dan fail-closed
  ambiguous no-resend. Local gates: 32 targeted, 269 payment regression, dan
  3 disposable PostgreSQL concurrency/claim tests PASS. Frontend/Telegram live/
  production belum diklaim.

## Sedang dipersiapkan

- B04 Promo Management: **LOCAL COMPLETE / AUTOMATED TESTED / LOCAL BUILD PASS /
  LOCAL BROWSER SMOKE PASS**. Production belum diverifikasi, belum dideploy,
  dan out of scope untuk checkpoint ini.
- B11 regression/Telegram E2E: **IN PROGRESS / BLOCKED ON ENVIRONMENT** —
  checkpointed on separate branch `feat/b11-payment-regression-e2e` at
  `06e5270`, **not merged to main** (B11 code not in this branch/main).
  B11B+C **DONE / VERIFIED** (commit `9658a0e` on B11 branch; real PostgreSQL
  16: 10 passed; non-PG regression: 560 passed / 4 skipped; senior review
  PASS; production source unchanged). B11D readiness **DONE** (staging reject
  harness ready; 29 staging harness tests PASS; 93 targeted transaction
  regression PASS). B11D live controlled reject E2E **BLOCKED — STAGING
  RESOURCE MISSING** (dedicated staging PostgreSQL, staging bot/token +
  expected bot ID, staging allowlists missing). NOT a source defect;
  production untouched; B11 overall NOT DONE.
- B12 automated/local PostgreSQL rehearsal + shared roundtrip: **DONE /
  VERIFIED** (synthetic, branch `feat/b12-postgres-roundtrip`) — real
  PostgreSQL 16.15 disposable localhost-only (`viralinmas_b12_test` /
  `viralinmas_b12`), fresh Alembic head `a1b2c3d4e5f6` + second upgrade
  safe/no-op, synthetic legacy SQLite import, normalization, FK/semantic
  integrity, sequence reset, transactional rollback, import safety guards,
  external → Web dan Web → external roundtrip via independent sessions/
  connections, isolation, schema contract; **10 B12 PG PASS**, **14 import
  regression PASS**, **816 full backend PASS / 10 skipped**; production
  untouched, snapshot NOT READ. B12 overall tetap **IN PROGRESS / OWNER
  OPERATIONAL GATE REMAINS** (final rehearsal dari snapshot production
  terbaru hanya setelah explicit OWNER authorization; production NOT
  verified). Bukan payment-bot runtime integration / production parity /
  production connectivity (payment-bot repo intentionally not read).
- Final PostgreSQL migration rehearsal dari snapshot production terbaru
  (OWNER-authorized operational gate, bukan source implementation blocker).
- Shared schema/user/payment roundtrip pada database development/staging.
- B05 frontend integration dan final local OWNER browser smoke.

## Belum dipindahkan penuh

- Rejoin approval/recovery queue.
- Package/channel destructive delete policy.

## Hold sampai parity Payment Bot selesai

- Marketplace customer-facing.
- Payment gateway publik.
- Customer portal.
- Multi-bot expansion.

## Transaction approval rule

Web tidak boleh menganggap transaksi selesai hanya karena `status=approved`. Approval harus mempertahankan contract final Payment Bot: provisioning/reuse access, delivery Telegram yang retry-safe, entitlement grant/extend, promo finalization, audit, dan idempotency.

## Audit setelah Transaction Decision Batch 2

Prioritas berikutnya:
1. **B03F Telegram Staging / Non-Production E2E** — controlled staging happy-path PASS; recovery contract, no-resend saat ambiguous, dan produksi tetap terkunci.
2. **B04 Promo Management** — LOCAL COMPLETE / AUTOMATED TESTED / LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS; production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini.
3. PostgreSQL migration rehearsal + shared schema/user/payment roundtrip.
4. B05 frontend integration + local OWNER browser smoke.
5. **B06 Support Actions** — BACKEND LOCAL COMPLETE / AUTOMATED TESTED /
   DISPOSABLE POSTGRESQL VERIFIED; frontend/Telegram live/production belum.
6. **B07 Rejoin/restore management** — next planned batch.
7. Package/channel destructive delete policy.

Batas safety Batch 2:
- Development action `worker_ready=true` tetapi `execution_enabled=false`.
- Production execution memerlukan tiga gate + expected bot ID + exact DB allowlist + CLI `--execute-production`.
- Worker tidak dimasukkan ke PM2 default pada batch ini.
- `package_type=vs` tetap diblokir dari flow approval Payment Bot.
- approval tetap diblokir bila `transaction_items` kosong; fuzzy mapping tidak diperbolehkan.
- ambiguous Telegram delivery tidak auto-resend dan memerlukan recovery manual.
