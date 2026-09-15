# VIRALINMAS Web — Current Task

**Status:** ACTIVE — B11 IN PROGRESS / BLOCKED ON ENVIRONMENT
**Updated:** 2026-09-15

## Current focus

**B11 — Payment regression + Telegram E2E** — **IN PROGRESS / BLOCKED ON
ENVIRONMENT** (bukan defect source).

- B11B+C — automated retry/idempotency/PostgreSQL regression: **DONE / VERIFIED**
  (local commit `9658a0e`).
- B11D readiness: **DONE** — harness staging reject E2E siap tanpa perubahan
  kode (29 staging harness tests PASS, 93 targeted transaction regression PASS).
- B11D controlled Telegram reject E2E: **BLOCKED — STAGING RESOURCE MISSING**
  (dedicated staging PostgreSQL, staging bot token/expected bot ID, dan
  staging allowlists tidak tersedia di environment lokal).

## B11B+C — DONE / VERIFIED (local commit `9658a0e`)

**B11B+C — Automated Payment Retry / Idempotency / PostgreSQL Regression**

- Commit lokal: `9658a0e` — test(payment): harden retry and postgres idempotency.
- Real PostgreSQL 16 (disposable local, semua Telegram flag false):
  **10 passed / 0 failed** (`test_payment_b11_retry_idempotency.py` 7,
  `test_payment_b11_postgres.py` 3).
- Non-PG backend regression: **560 passed, 4 skipped, 0 failed**.
- Senior final review: **PASS**; P0/P1/P2: none.
- Production source changed: **NO**.

Scope (B11B+C):

- Safe retry → success → exactly-once entitlement (failure BEFORE
  `delivery_started_at`; canonical `fail_processing_action` +
  `retry_failed_action` + real claim/execution path).
- Ambiguous delivery: durable `delivery_started_at` + generic retry blocked +
  canonical `recover_ambiguous_transaction_action` (NOT_DELIVERED).
- Reject path full execution dan re-entry idempotency.
- Concurrency: SKIP LOCKED, one action/two sessions, distinct users respecting
  `ux_transactions_one_active_per_user`, claim/commit/close boundary + fresh
  verification session.
- `next_attempt_at` future/due/null via real claim query.
- Zero real Telegram calls; real PostgreSQL + deterministic fake client only.

## B11D — readiness DONE, live reject E2E BLOCKED

**B11D — Controlled Telegram Staging E2E Readiness + Execution Plan**

Readiness:

- Existing B03F staging harness (`telegram_transaction_worker_staging_e2e.py`)
  supports REJECT action end-to-end: CLI claim (`claim_next_staging_transaction_action`
  matching approve+reject) + `execute_transaction_decision_action` dispatcher →
  `execute_rejection_action`; queue path `queue_transaction_decision(decision="reject")`;
  staging gates fail-closed (DB identity, bot `get_me`, allowlists, `--execute-staging`,
  `--max-jobs`, dry-run default).
- 29 staging harness tests PASS; targeted transaction regression 93 PASS.
- No code change required.

Live execution (BLOCKED):

- Exactly one controlled staging reject E2E belum dapat dijalankan:
  dedicated staging PostgreSQL, staging bot token + expected bot ID, dan
  staging recipient/package/chat/static-link allowlists **tidak tersedia lokal**.
- Safety evidence saat percobaan: dry-run pada environment development
  melakukan ZERO Telegram mutation; percobaan staging di bawah APP_ENV=test
  diblokir dengan benar; production tidak pernah disentuh; tidak ada secrets
  yang dicetak; working tree tetap clean.
- Ini BUKAN source-code defect; hanya blocker environment.

## Out of scope

- Live broadcast or Telegram delivery (di luar B11D controlled reject staging).
- Production/VPS access.
- Production migration or deploy.
- Broad broadcast redesign.
- Payment backend changes.
- B12 dan seterusnya (PLANNED only).

## Status recap

### SUDAH

- B09B/B09C/B09D merged/stable di main.
- B10 merged/stable di main (`51532c6`).
- B11B+C DONE / VERIFIED: commit lokal `9658a0e`; PostgreSQL 16 10 passed;
  non-PG regression 560 passed; senior final review PASS.
- B11D readiness DONE: harness reject staging E2E siap; 29 staging harness
  tests + 93 targeted transaction regression PASS; tanpa perubahan kode.

### PROSES

- B11D controlled Telegram reject E2E — BLOCKED karena staging resources
  (database, bot, allowlists) belum tersedia di environment lokal.

### BELUM

- B11 exit gate: satu controlled staging reject E2E setelah staging resources
  dipulihkan (satu real allowlisted send; transaction rejected; action
  completed; reject.finalize audit exactly once; entitlement delta zero; rerun
  mengirim nothing).
- B11 overall NOT DONE sampai exit gate di atas lulus.
- Production verification/deployment (NOT VERIFIED / NOT DEPLOYED).