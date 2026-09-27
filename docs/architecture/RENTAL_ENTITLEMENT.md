# Rental Entitlement V1

## Scope

COM-012 adds the provider-neutral, time-bounded commercial right for a paid
`RENTAL` order item:

```text
Customer
  → CommerceOrder + immutable CommerceOrderItem duration snapshot
  → canonical CommercePayment PAID
  → CommercePurchase PAID
  → RentalEntitlement ACTIVE / effectively EXPIRED
  → canonical zero-or-one rental-backed BotInstance (R02 identity link)
  → future provisioning adapter/job (not implemented here)
```

This domain records the customer's right. It does not create an invite link,
add or remove a Telegram member, call a bot, provision a runtime, or report
fake provisioning success. Payment Bot and 9Router are outside this boundary.

## Immutable duration snapshot

`ProductOffer.duration_days` is mutable catalog data, so entitlement creation
must never read it. New orders copy it server-side to nullable
`CommerceOrderItem.duration_days`:

- `RENTAL` requires an integer from 1 through 3650 days, matching the existing
  catalog write contract;
- `SOURCE` requires `duration_days = NULL`;
- checkout/order clients cannot choose the duration;
- changing a catalog offer later does not change an existing order or right.

The migration intentionally leaves the column nullable for historical rows.
A historical RENTAL item without a provable snapshot fails closed during
materialization. No duration is guessed from the current catalog. Any audited
historical backfill is a separate future operation.

## Canonical purchase and entitlement

`CommercePurchase` remains the single canonical paid-purchase model, unique
per order item. The provider-neutral post-payment coordinator routes each
immutable item by type:

- `SOURCE` → `CommercePurchase` + `SourceDeliveryEntitlement`;
- `RENTAL` → `CommercePurchase` + `RentalEntitlement`.

`RentalEntitlement` has an opaque `RNT-…` public reference and binds the same
purchase, customer, order, product, plan, and offer. It copies the order-item
duration and stores:

```text
starts_at  = canonical CommercePurchase.purchased_at / verified paid_at
expires_at = starts_at + duration_days
```

All entitlement timestamps use UTC-aware domain values. Browser time is never
accepted. Each later paid RENTAL order item creates a new purchase and a new
entitlement; V1 does not merge periods, stack duration, extend an older right,
or auto-renew.

## Status and expiry

The only V1 states are `ACTIVE` and `EXPIRED`. Customer reads calculate an
effective status from the persisted state plus the current server time:

- before `expires_at`: `ACTIVE`;
- at or after `expires_at`: `EXPIRED`.

Therefore an overdue row persisted as `ACTIVE` is still reported honestly as
`EXPIRED` without a scheduler. `expire_due_rental_entitlements` may persist
that transition idempotently, but COM-012 installs no cron, worker, PM2
process, or read-side mutation.

## Transaction and relational integrity

Verified provider processing synchronizes payment → order and materializes
SOURCE/RENTAL rights in the same caller-owned transaction. Granting locks the
order, requires exactly one matching PAID payment, and validates amount,
currency, paid timestamp, item type, and duration snapshot. Exceptions abort
the transaction; there is no intentionally supported partial payment/order/
purchase/entitlement commit.

Database constraints provide the final concurrency and identity boundary:

- one `CommercePurchase` per immutable order item (existing COM-011 rule);
- one `RentalEntitlement` per purchase;
- composite `(purchase_id, customer_id)` foreign key to the purchase;
- composite `(purchase_id, order_id, product_id, plan_id, offer_id)` foreign
  key to the same purchase commerce identity;
- positive bounded duration and `expires_at > starts_at` checks.

Order locking plus unique constraints makes webhook retry and concurrent
materialization idempotent. These guarantees do not rely only on service
validation.

## Customer boundary

Owned read endpoints are:

- `GET /api/v1/customer/rentals`
- `GET /api/v1/customer/rentals/{entitlement_reference}`

They resolve the authenticated `CustomerSession`, revalidate the complete
entitlement → purchase → order → immutable item identity, and return `404` for
malformed, missing, corrupt, or cross-customer references. Responses contain
only public order/purchase/entitlement references, catalog snapshots,
duration, timestamps, and effective entitlement status. They
omit numeric/internal IDs, provider IDs, bot credentials, and provisioning
data. There is no customer grant/mutation endpoint.

The local customer portal view is `/app/rentals`. The existing
public-storefront rule that blocks `/app` is unchanged; production exposure is
a separate deployment decision.

## RentalEntitlement → BotInstance identity link (RENTAL-WEB-R02, DONE LOCAL)

R02 adds a **control-plane identity link only**:

```text
RentalEntitlement
  → zero-or-one canonical BotInstance (rental-backed)
```

This is deliberately **not** provisioning. Nothing in this boundary creates a
process, container, or network call. `RENT-004` Isolated Instance Provisioning
remains `PLANNING`.

Migration `e8d7c6b5a4f3` (parent `c8f3d2a5e1b7`) adds to `bot_instances`:

- nullable `rental_entitlement_id` plus index
  `ix_bot_instances_rental_entitlement_id`;
- `uq_bot_instances_rental_entitlement` — UNIQUE, so one entitlement can own at
  most one instance (PostgreSQL treats `NULL`s as distinct, which is what keeps
  legacy and INTERNAL rows valid);
- `fk_bot_instances_rental_entitlement` — single-column FK to
  `rental_entitlements.id`, `ON DELETE RESTRICT`;
- `uq_rental_entitlements_id_customer` on `rental_entitlements(id,
  customer_id)`, required before the composite FK can exist;
- `fk_bot_instances_rental_entitlement_customer` — composite FK
  `(rental_entitlement_id, customer_id)`, so an instance can never claim an
  entitlement belonging to a different customer;
- `ck_bot_instances_rental_requires_customer` — a rental-backed row must be
  `ownership = 'customer'` with a non-null `customer_id`.

The composite FK is what makes entitlement/customer identity **DB-enforced**
rather than service-validated. The downgrade drops the composite FK *before*
`uq_rental_entitlements_id_customer`, because PostgreSQL will not drop a
constraint another constraint depends on.

Service behavior:

- `ensure_instance_for_rental_entitlement` is idempotent for an exact retry
  (same `instance_key`, `definition_id`, `release_id`) and returns the existing
  canonical instance;
- a conflicting retry raises `RentalEntitlementInstanceError` rather than
  silently returning a different instance (fail-closed);
- an `IntegrityError` is recovered through a nested savepoint, never a broad
  caller-transaction rollback, so the losing session stays usable;
- `get_instance_for_rental_entitlement` is a deterministic entitlement →
  instance lookup, and `list_instances_for_expired_entitlements` applies
  effective expiry (`status` plus `expires_at`) so an overdue row persisted as
  `ACTIVE` is still found without a scheduler;
- exactly one `rental.bot_instance.link_entitlement` audit event per linkage.

### Verification status

- **SQLite/service level: verified.** Focused backend regression for
  `test_bot_instance.py`, `test_bot_instance_rental_link.py`,
  `test_rental_entitlement.py`, and the API surface passes.
- **Real PostgreSQL: verified (local, `DONE LOCAL`).** The owner supplied a
  disposable loopback database, so the two gated suites were actually executed
  against PostgreSQL 18.6 on `127.0.0.1:5432` (database `viralinmas_r02_test`)
  with `APP_ENV=test`, `RENTAL_LINK_POSTGRES_TEST=1`, and
  `RENTAL_ENTITLEMENT_POSTGRES_TEST=1`. Both were run twice — before and after
  the migration roundtrip — and **3 passed / 0 skipped** both times:
  `test_bot_instance_rental_link_postgres.py::test_concurrent_same_intent_one_canonical_instance`,
  `test_rental_entitlement_postgres.py::test_postgres_concurrent_retry_creates_exactly_one_purchase_and_rental`,
  and `test_rental_entitlement_postgres.py::test_postgres_rejects_cross_customer_rental_identity`.

Recorded evidence from that run:

- **Concurrency.** Two sessions released from a barrier both issued
  `INSERT INTO bot_instances` for the same entitlement; exactly one insert
  survived and the other raised SQLSTATE `23505` on
  `uq_bot_instances_rental_entitlement`. Both callers received the *same*
  canonical `bot_instances.id`, neither raised, and the losing session stayed
  usable afterwards (no aborted transaction, `in_nested_transaction()` false,
  further read plus an independent `commit()` succeeded).
- **Exactly-once state.** 1 `bot_instances` row for the entitlement, 1 distinct
  `rental_entitlement_id`, 1 row matching the instance-key prefix, and exactly 1
  `rental.bot_instance.link_entitlement` audit row. No duplicates, no partial
  transaction state.
- **Migration roundtrip.** `upgrade head` → `downgrade c8f3d2a5e1b7` (verified
  the column, index, and all four R02 constraints were gone) → `upgrade
  e8d7c6b5a4f3` → `downgrade -1` (verified again) → `upgrade head` →
  `alembic check` reported `No new upgrade operations detected.`
- **DB-enforced constraints.** Functional probes against the live database
  confirmed the exact constraint that rejects each bad shape: duplicate linkage
  → `23505` on `uq_bot_instances_rental_entitlement`; entitlement owned by a
  different customer → `23503` on
  `fk_bot_instances_rental_entitlement_customer`; rental link with
  `ownership = 'internal'` → `23514` on `ck_bot_instances_rental_requires_customer`;
  unknown `rental_entitlement_id` → `23503` on
  `fk_bot_instances_rental_entitlement`. Two valid independent linkages were
  accepted. `uq_rental_entitlements_id_customer` exists as the composite FK target.
- **Regression.** Full backend suite unchanged at **1686 passed / 24 skipped**;
  the focused R02 set with the PostgreSQL gates enabled is **65 passed /
  0 skipped**. The disposable `viralinmas_r02_test` database was dropped after
  the evidence above was captured.

Scope of this claim: local PostgreSQL only. Production verification, runtime
provisioning, token intake, start/stop, and Telegram calls remain unproven and
are not part of R02.

## Migration and deferred work

Migration `c8f3d2a5e1b7` is additive and reversible from COM-011 head
`b7e2c1a4d9f0`. It adds the nullable item snapshot, snapshot checks, rental
status enum, entitlement table, indexes, composite foreign keys, and unique
purchase constraint.

Migration `e8d7c6b5a4f3` is additive and reversible from `c8f3d2a5e1b7`. See
"RentalEntitlement → BotInstance identity link" above.

Explicitly deferred:

- real Telegram/bot/BotInstance provisioning (`RENT-004` stays `PLANNING`);
- runtime token/config intake or network calls;
- container or process creation, runtime start/stop;
- automatic renewal, extension, merging, or stacking;
- refund, cancellation, grace period, suspension, or revocation policy;
- historical duration backfill;
- scheduler/worker deployment and public customer-portal deployment.
