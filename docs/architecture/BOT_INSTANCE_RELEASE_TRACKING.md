# BotInstance Release Tracking V1

## Boundary

RENT-003 records an operator's explicit control-plane selection:

```text
BotDefinition
  → BotDefinitionRelease catalog
  → BotInstance selected release
  → append-only selection history
  → selected/current alignment read model
```

It does not deploy, install, start, stop, or inspect a runtime. A selected
release is not evidence of a deployed, running, or installed version.
RENT-004 owns future provisioning and RENT-005 owns future secure token intake.
COM-012 `RentalEntitlement` does not create a `BotInstance` in this batch.

## Relational integrity

Portable composite constraints enforce release ownership at the database
boundary:

- `bot_definition_releases`: `UNIQUE (id, definition_id)`;
- `bot_instances`: `UNIQUE (id, definition_id)`;
- `bot_instances (release_id, definition_id)` →
  `bot_definition_releases (id, definition_id)` with `ON DELETE RESTRICT`;
- history `(bot_instance_id, definition_id)` → matching instance identity;
- history `(from_release_id, definition_id)` and `(to_release_id,
  definition_id)` → matching release identities;
- history target release is required; source release is nullable for the first
  assignment.

`BotInstance.release_id` remains nullable so an instance may be explicitly
unassigned at creation. Migration `d9a4e6f1b2c3` validates existing non-null
assignments before installing the composite foreign key and fails rather than
repairing or guessing mismatched historical data.

## Evidence split (honest RENT-003 record)

VERIFIED on this branch: RENT-003 implementation, SQLite 42 focused tests,
code review, and the presence of 2 newer PostgreSQL lifecycle-race tests.

PENDING (not executed here): execution of those 2 newest PostgreSQL
lifecycle-race tests and the final PostgreSQL migration roundtrip after the
latest race fix. Earlier historical PostgreSQL evidence remains valid only
for the state that was actually executed at that time.

## Assignment and concurrency

Only OWNER may call the release assignment operation. The service locks the
instance row, reloads committed state, then requires the target release to
exist, belong to the instance definition, and be active. Any active release
may be selected; version strings are not ordered and a non-current release is
valid for an explicit rollback/manual selection.

Selecting the already-selected release is an idempotent no-op. A real
transition updates the instance, appends exactly one structured history row,
and appends the normal owner `AuditLog` in the same transaction. Changing the
definition's current release does not update instances. Deactivating a release
already selected by an instance does not silently move it.

The application exposes no unassign operation in V1 and no public/customer
self-selection endpoint.

## History and read model

`bot_instance_release_history` is append-only by application contract. It
stores only relational identifiers, the responsible admin identifier, and a
timestamp; it stores no token, secret, runtime credential, or deployment
result. Creation with a selected release records `NULL → release`; each later
real switch records `previous → target`. Reads use `(created_at, id)` ordering.

Instance detail exposes:

- selected release/version and whether it remains active;
- definition current release/version;
- `UNASSIGNED`, `CURRENT`, `NON_CURRENT`, or `INACTIVE_SELECTED`.

`INACTIVE_SELECTED` is a warning about historical control-plane selection,
not an automatic migration trigger. ADMIN may read instance alignment and
history; mutation remains OWNER-only and requires an explicit UI confirmation.

## Deferred work

- isolated runtime provisioning or deployment;
- secure bot-token/config intake;
- runtime health or actual deployed-version observation;
- automatic upgrade, rollback, release ordering, or fleet rollout policy;
- customer release controls;
- linking a rental entitlement to a provisioning workflow.
