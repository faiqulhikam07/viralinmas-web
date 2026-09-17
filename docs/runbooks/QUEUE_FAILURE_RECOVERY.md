# Runbook: Queue Failure / Dead-Letter Recovery (OPS-007)

> Audience: OWNER / on-call admin.
> Scope: `telegram_actions`, `broadcast_jobs`, `expiry_notifications` queues.
> Golden rule: **when in doubt, do not retry.** Telegram deliveries that may
> have already started are resolved by explicit human decision only.

## 1. Observing queue health

- Owner/admin read: `GET /api/v1/operations/queues`
- One-shot CLI: `python scripts/run_operations_checks.py`
- Health components: `queue:<name>` (`system:disk`, `system:memory` via
  `/api/v1/operations/system`), alerts under `queue:<name>:failed` and
  `queue:<name>:stale` fingerprints.

Per-queue metrics (read-only, never mutated by the collector):

| Metric | Meaning |
|---|---|
| pending | rows in `planned` |
| processing | rows currently claimed |
| stale_processing | claimed longer than the canonical stale window (120s) |
| failed | rows in `failed` |
| retryable | failed within retry budget AND NOT ambiguous |
| ambiguous | failed with `delivery_started_at`/`delivery_checkpoint` payload evidence |

Classification: `healthy` → `warning` (failed>0 or pending>1000) →
`critical` (stale>0 or ambiguous>0).

## 2. Failure classes

### 2.1 Retry-safe failure
- Shape: `failed`, `attempt_count < 3`, **no** delivery evidence in payload.
- The canonical worker's own reclaim rules may pick these up again.
- OWNER action: none required; monitor until it clears. If the count keeps
  growing, check Telegram API health and bot token validity first.

### 2.2 Ambiguous Telegram delivery (DEAD LETTER — never auto retry)
- Shape: `failed` with `delivery_started_at` or `delivery_checkpoint` in
  `payload`. The Telegram API may have actually delivered the message before
  the error surfaced.
- **MUST NEVER be auto retried** — a retry risks a duplicate entitlement
  action (double invite/revocation) for one payment.
- Resolution is the canonical manual recovery path only:
  - `payment_transaction_worker_service.recover_ambiguous_transaction_action()`
    and the OWNER recovery endpoints (`/operations/payment-manual/...`).
  - Decide from real Telegram state: if the invite/message WAS delivered,
    finalize as completed; if proven not delivered, allow controlled retry.
- These rows are the V1 dead-letter set: they stay `failed` durably until an
  OWNER resolves them explicitly.

### 2.3 Stuck processing (stale)
- Shape: `processing` with `locked_at` older than the stale window
  (worker died mid-claim, crash, network partition).
- The canonical worker reclaims stale processing rows itself per its stale
  recovery contract (`claim_next_*` candidates + stale manual finalization).
- OWNER action: if stale count persists across several collector runs,
  verify the worker process is actually running; do NOT manually flip
  statuses in SQL.

### 2.4 broadcast_jobs / expiry_notifications failures
- Lower risk (no entitlement coupling). Broadcast failures are skip-classified
  (blocked/deactivated users are not "failures" in the alerting sense).
- OWNER action: inspect job counters via the admin panel; re-run a broadcast
  only as a NEW job, never by mutating a failed one.

## 3. OWNER manual recovery checklist

1. `GET /api/v1/operations/queues` — identify queue + classification.
2. For ambiguous telegram_actions: query the specific action rows (id, user,
   package, payload evidence) through the recovery API — never raw SQL.
3. Apply the canonical recovery endpoint matching the action type.
4. Re-run `python scripts/run_operations_checks.py` to confirm the alert
   resolves (collector resolves alerts only when the underlying condition is
   actually healthy — recovery is deterministic per fingerprint).
5. Record the decision in the incident/alert resolution note.

## 4. What must NEVER be auto retried

- Any failed action with `delivery_started_at` or `delivery_checkpoint`
  payload evidence (ambiguous Telegram delivery).
- Anything already at `attempt_count >= 3` (canonical max attempts).
- Cancelled rows (terminal state).
- Anything whose finalization was already observed by the user (entitlement
  already granted/revoked) — duplicates are worse than silence.

The monitoring collector enforces this by construction: it is read-only and
its `retryable` metric excludes ambiguous rows entirely.
