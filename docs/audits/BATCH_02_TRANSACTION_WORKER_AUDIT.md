# Batch 02 — Transaction Decision Worker / Finalizer Audit

Status: **implemented locally, production execution locked by default**.

## Scope completed

- Transaction decision outbox contract upgraded to version 2.
- New actions are `worker_ready=true`.
- `execution_enabled` only becomes true when all production gates are true:
  - `APP_ENV=production`
  - `TELEGRAM_LIVE_EXECUTION=true`
  - `TELEGRAM_TRANSACTION_EXECUTION_ENABLED=true`
- Production worker claims only exact payment transaction action types with the version-2 contract.
- Approval claims transaction `pending -> processing` before Telegram access delivery.
- Approval loads exact `transaction_items`; fuzzy package mapping remains forbidden.
- Static package links are reused directly.
- Dynamic package access creates/reuses `personal_invite_links` with `creates_join_request=true`.
- Personal invite persistence failure performs best-effort Telegram revoke cleanup.
- Telegram access message follows the Payment Bot final approval wording/shape.
- Delivery uses a persisted `delivery_started_at` marker and post-send `delivery_checkpoint`.
- Approval finalization changes `processing -> approved`, consumes promo reservation, and grants/extends expiry-aware entitlement in the same DB finalization transaction.
- Rejection finalizes `pending -> rejected`, releases promo/reservation, sends the rejection reason, and completes the outbox action.
- Approval finalization can be retried without re-sending Telegram when `delivery_checkpoint` already exists.
- Production worker requires exact database allowlist, expected Telegram bot ID, and explicit CLI `--execute-production`.

## Safety decisions

### Development remains non-live

Local development can queue and inspect transaction actions, but does not call Telegram or change transaction status because execution gates stay false by default.

### Ambiguous delivery is fail-closed

If delivery has started but a durable Telegram delivery checkpoint cannot be guaranteed, the worker blocks automatic resend. This avoids duplicate access/rejection messages. The action is marked for manual verification/recovery.

This includes the unavoidable process/network crash window between Telegram accepting `sendMessage` and the database durably recording its response.

### Production worker is not auto-started by PM2 yet

The worker script exists, but it is intentionally not added to the default PM2 ecosystem during this batch. Production enablement must happen only after PostgreSQL/staging rehearsal and owner approval.

## Validation completed in audit environment

- Python compileall for affected backend code/scripts: PASS.
- Targeted transaction decision/worker/Telegram client + expiry/membership regression tests: **37 passed**.
- `git diff --check`: PASS.
- Full pytest suite: collection blocked by missing audit-environment dependency `pwdlib`; this is environment setup, not a Batch 2 assertion failure.
- Full PostgreSQL integration test: NOT RUN — requires real development/staging PostgreSQL.
- Live Telegram test: NOT RUN — intentionally blocked.
- Frontend full lint/build: NOT RUN in ZIP audit environment because `node_modules` is not present.

## Remaining transaction-specific work before production cutover

1. Real PostgreSQL integration rehearsal of approve/reject with disposable test data.
2. Staging Telegram E2E using a dedicated test bot/user/group allowlist.
3. Owner recovery UI/runbook for `ambiguous_delivery=true` actions.
4. Decide when transaction production worker is added to PM2/system process management.
5. Validate coexistence/cutover rule so Telegram owner panel and web worker cannot approve the same transaction concurrently during migration.

## Next feature batch recommendation

Before broadening scope, do a small **Batch 03A — Transaction Recovery & Staging Harness**. After that continue **Promo Management**, then Manual Sale/Claim, Support actions, and Rejoin.
