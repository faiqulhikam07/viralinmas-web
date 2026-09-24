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
  → future provisioning adapter/job (not implemented here)
```

This domain records the customer's right. It does not create an invite link,
add or remove a Telegram member, call a bot, create a `BotInstance`, or report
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

## Migration and deferred work

Migration `c8f3d2a5e1b7` is additive and reversible from COM-011 head
`b7e2c1a4d9f0`. It adds the nullable item snapshot, snapshot checks, rental
status enum, entitlement table, indexes, composite foreign keys, and unique
purchase constraint.

Explicitly deferred:

- real Telegram/bot/BotInstance provisioning;
- runtime token/config intake or network calls;
- automatic renewal, extension, merging, or stacking;
- refund, cancellation, grace period, suspension, or revocation policy;
- historical duration backfill;
- scheduler/worker deployment and public customer-portal deployment.
