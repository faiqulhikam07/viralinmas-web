# Current Task

## ACTIVE TASK

Payment Bot -> Web migration, per batch.

## STATUS

`BATCH 2 TRANSACTION DECISION WORKER/FINALIZER IMPLEMENTED LOCALLY`

## BATCH 2 COMPLETED

- Transaction outbox contract v2 dan `worker_ready=true`.
- Development tetap `execution_enabled=false`; production gate explicit.
- Production transaction worker + exact DB/bot allowlist safety.
- Approval claim `pending -> processing`.
- Exact `transaction_items`; tidak ada fuzzy package mapping.
- Static link atau create/reuse personal invite join-request.
- Delivery-start marker + durable delivery checkpoint.
- Retry finalization setelah delivery checkpoint tidak mengirim ulang Telegram.
- Finalize `processing -> approved`, promo consume, expiry-aware entitlement grant/extend.
- Reject `pending -> rejected`, promo release, reason notification.
- Ambiguous delivery fail-closed dan tidak automatic resend.

## VALIDATION

- Python compileall affected backend/scripts: PASS.
- Targeted transaction decision/worker/Telegram client + expiry/membership regression pytest: 37 passed.
- `git diff --check`: PASS.
- Full pytest collection: blocked by missing `pwdlib` in audit environment.
- Real PostgreSQL integration: NOT RUN in audit environment.
- Live Telegram: NOT RUN by design.
- Frontend full lint/build: NOT RUN because audit ZIP has no `node_modules`.

## NEXT BATCH RECOMMENDATION

**Batch 03A — Transaction Recovery & Staging Harness**

1. recovery decision for `ambiguous_delivery=true` after owner verifies Telegram state;
2. disposable PostgreSQL E2E transaction fixtures;
3. staging test-bot/test-user/test-group allowlist;
4. approve + reject full E2E without production recipients;
5. define Telegram owner-panel/web cutover concurrency rule.

Setelah 03A, lanjut Promo Management.

## STILL OPEN

- Fresh production snapshot migration rehearsal dan shared roundtrip.
- Promo management.
- Manual sale/claim action.
- Support reply/close/reopen.
- Rejoin approval.
- Package/channel destructive delete policy.
- Production email-owner auth + OWNER approval for ADMIN tetap roadmap menjelang VPS.
- Transaction worker belum auto-start di PM2; production enablement menunggu staging/rehearsal + owner approval.
