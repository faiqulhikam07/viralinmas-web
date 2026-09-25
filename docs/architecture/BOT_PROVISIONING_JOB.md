# Bot Provisioning Job V1 (RENT-004A)

## Boundary

RENT-004A establishes only the provider-neutral provisioning control-plane
contract:

```text
RentalEntitlement ACTIVE
  → explicit OWNER provisioning request
  → immutable BotProvisioningJob snapshot (PENDING)
  → future trusted runtime executor (not implemented)
  → future BotInstance/runtime evidence (not created here)
```

This batch performs no runtime execution, token intake, filesystem/network
action, Telegram call, PM2/Docker operation, Payment Bot/9Router mutation,
or production/deploy action.

## Job model

`bot_provisioning_jobs` stores only control-plane identity:

- opaque `PRV-…` job reference;
- `rental_entitlement_id`, `customer_id`, `product_id`, `plan_id`, `offer_id`;
- `bot_definition_id`, `selected_release_id`, frozen `selected_release_version`;
- nullable `bot_instance_id` reserved for the future trusted executor;
- `state`, `attempt_count`, sanitized `last_error_code`;
- `requested_by_admin_id`, `created_at`, `updated_at`.

It never stores a bot token, API key, secret, credential, filesystem path,
command, stack trace, or provider raw response.

## Immutable snapshot

At creation the service derives customer/product/plan/offer server-side from
the canonical entitlement → purchase → order → item chain. Browser/admin
input may supply only an allowed `release_id` (or omit it to use the active
current release). Later changes to definition current release never alter a
queued job. `selected_release_version` is frozen text for audit readability;
relational identity is enforced by the composite release/definition key.

## Relational integrity

Portable composite UNIQUE/FK constraints, consistent with COM-011/012 and
RENT-003:

- new `UNIQUE (bot_definitions.id, product_id)` target;
- new `UNIQUE (rental_entitlements.id, customer_id, product_id, plan_id,
  offer_id)` target;
- job → entitlement `(rental_entitlement_id, customer_id, product_id,
  plan_id, offer_id)`;
- job → definition `(bot_definition_id, product_id)`;
- job → release `(selected_release_id, bot_definition_id)`;
- partial unique `ux_bot_provisioning_jobs_one_active_per_entitlement` on
  `(rental_entitlement_id)` where state is `PENDING`/`RUNNING`, portable on
  PostgreSQL and SQLite.

## State machine and idempotency

V1 states are `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`.
Only these transitions exist in RENT-004A:

- OWNER enqueue creates `PENDING` (or reuses the existing active job);
- OWNER may cancel only `PENDING` → `CANCELLED`;
- no public/admin path sets `RUNNING`/`SUCCEEDED`/`FAILED`;
- no `mark success`, `mark running`, `bot_instance_id` injection, or shell
  execution endpoint exists;
- `RUNNING`/`SUCCEEDED`/`FAILED` are reserved for the future trusted
  executor.

One entitlement has at most one non-terminal job. A repeated identical
request returns the existing active job. A terminal `CANCELLED` job does not
resurrect; a later explicit request creates a new `PENDING` row after the
old row leaves the active set. There is no automatic retry worker.

## BotInstance boundary

Enqueue never creates a `BotInstance`. Existing manually-created instance
behavior is unchanged. Only the future trusted provisioning executor may
create runtime state, record success evidence, and bind `bot_instance_id`.

## APIs and UI

- `POST /api/v1/bot-provisioning-jobs` OWNER-only enqueue;
- `GET /api/v1/bot-provisioning-jobs` and
  `GET /api/v1/bot-provisioning-jobs/{job_reference}` OWNER/ADMIN read;
- `POST /api/v1/bot-provisioning-jobs/{job_reference}/cancel` OWNER-only
  cancel while `PENDING`;
- opaque references externally (`RNT-…` in, `PRV-…` out); no customer_id,
  product_id, plan_id, definition, release, or bot_instance injection.
- internal admin UI: `/admin/provisioning` list/detail/filter/enqueue/
  cancel-PENDING and `/admin/provisioning/[reference]` detail.
- both screens state: “Control-plane request only — runtime provisioning is
  not executed by this screen.” No fake progress.

## Migration

`a4f1c2d3e5b6` chains from RENT-003 `d9a4e6f1b2c3`, is additive/reversible,
validates existing rental/definition identity before adding the new UNIQUE
targets, and creates the job table plus indexes and the partial-active
unique index.

## Deferred work

- actual isolated runtime executor;
- RENT-005 secure token intake;
- runtime provider choice;
- real `BotInstance`/runtime creation and success evidence;
- production deployment.
