# Source Delivery Entitlement V1

## Scope

COM-011 implements the canonical post-purchase layer for `SOURCE_CODE` offers:

```text
Customer
  → CommerceOrder + immutable CommerceOrderItem
  → canonical CommercePayment PAID
  → CommercePurchase PAID
  → SourceDeliveryEntitlement ACTIVE
  → explicitly granted SourceArtifactRelease metadata
  → customer-owned download boundary
```

This domain is separate from Payment Bot `VipEntitlement`. COM-012 now creates
its own provider-neutral `RentalEntitlement`; bot provisioning remains a later
boundary and is never performed by SOURCE delivery.

## Canonical records

- `commerce_purchases`: one paid purchase per immutable order item. It binds
  customer, order, order item, canonical payment, product, plan, offer, and
  purchase timestamp. V1 has only the observed state `PAID`; no refund or
  license policy is invented.
- `source_delivery_entitlements`: one `SOURCE_CODE` entitlement per purchase,
  explicitly bound to the same customer/order/product/plan/offer. Status is
  `ACTIVE` or reserved `REVOKED`; there is no public/client mutation endpoint.
- `source_artifact_releases`: versioned metadata only. It stores a strict
  logical artifact reference, version, release timestamp, active/retired
  status, and optional SHA-256 checksum. It never stores ZIP bytes, a raw
  filesystem path, bucket credentials, or a secret-bearing artifact.
- `source_delivery_entitlement_releases`: explicit version grants. Only active
  releases that existed no later than canonical `paid_at` are attached at the
  first entitlement grant. Future releases are not granted implicitly because
  update/support policy is still undecided. The row repeats product/plan solely
  as composite-FK identity, so it cannot connect an entitlement to a release
  from another product or plan.

Migration `b7e2c1a4d9f0` is additive and reversible from
`c4a91f2e7b60`.

## Grant boundary

`grant_paid_source_entitlements` runs inside the provider-neutral webhook
transaction after canonical payment→order synchronization. It locks the order
and requires:

- order status exactly `PAID`;
- exactly one canonical payment with status `PAID` and non-null `paid_at`;
- payment amount/currency equal to the order;
- immutable order item type exactly `source`.

Unique order-item purchase and purchase-entitlement constraints, together
with the order lock, make retry/concurrent grant idempotent. A RENTAL item is
ignored. The webhook never opens storage and never sends a file; it only
materializes provider-neutral purchase/entitlement records.

## Database relational integrity

The database does not rely on service checks or subqueries inside `CHECK`.
Portable composite `UNIQUE` targets plus `ForeignKeyConstraint` enforce:

- purchase `(order_id, customer_id)` → order `(id, customer_id)`;
- purchase `(order_item_id, order_id)` → item `(id, order_id)`;
- purchase `(payment_id, order_id)` → payment `(id, order_id)`;
- purchase item/product/plan/offer → the same immutable order-item identity;
- entitlement purchase/customer and purchase/order/product/plan/offer → the
  same purchase;
- explicit grant entitlement/product/plan and release/product/plan → the same
  product/plan identity.

All relevant columns are non-null. The same constraints are exercised with
SQLite foreign keys enabled and real disposable PostgreSQL. Direct mismatched
row inserts are expected to raise `IntegrityError`; service validation is not
treated as database proof.

## Artifact and download boundary

Artifact references accept only letters, digits, dot, underscore, and dash,
must start alphanumeric, and reject `..`, slash, backslash, percent-encoded
path input, and other path syntax. There is no public artifact-registration
API and no customer-selected product/order/payment/provider state.

Customer read endpoints:

- `GET /api/v1/customer/entitlements`
- `GET /api/v1/customer/entitlements/{entitlement_reference}`
- `GET /api/v1/customer/entitlements/{entitlement_reference}/releases/{release_reference}/download`

Every query starts from the authenticated customer and an opaque public
reference, then revalidates entitlement → purchase → order → order item and
explicit grant → release ownership/product identity. Cross-customer, corrupt,
and invalid chains fail closed before storage is opened; normal ownership
misses return the same `404` shape.
Responses expose product/plan/offer snapshots, public references, timestamps,
version/status, and optional checksum; they omit numeric IDs, logical storage
references, raw paths, credentials, and secrets.

`SourceArtifactStorage` is the secure future adapter interface. No storage
backend is approved in V1, so metadata reports `download_available=false` and
the verified download endpoint returns `503` after ownership/release checks.
No fake ZIP or URL is generated. Retired releases are excluded and cannot be
newly delivered.

## Customer UI

`/app/purchases` lists owned SOURCE_CODE purchases, entitlement status, and
explicitly granted active version metadata. Download is visibly disabled while
the storage adapter is absent. Public-storefront route exposure remains under
the existing deployment contract; COM-011 performs no deployment or route-gate
change.

## Deferred decisions

- license text/type and redistribution terms;
- support duration and future-version/update policy;
- sanitized artifact build/release process;
- storage provider, retention, signed/streamed delivery implementation;
- revocation/refund effects;
- Rental provisioning and BotInstance lifecycle after the COM-012 commercial
  entitlement boundary.
