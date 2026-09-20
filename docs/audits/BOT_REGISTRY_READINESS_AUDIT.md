# WEB Bot Registry Readiness Audit

**Audit date:** 2026-09-21
**Branch/checkpoint:** `audit/web-bot-registry-readiness` @ `8b4c04f`
**Reference:** [`docs/architecture/BOT_INTEGRATION_CONTRACT.md`](../architecture/BOT_INTEGRATION_CONTRACT.md)

## Scope and boundary

This is a read-only implementation audit. No source, migration, frontend,
database, Telegram, deployment, or secret changes were made.

The audit covers the existing Web Bot Registry, heartbeat API, operational
health integration, Monitor Bot `/bots`, frontend registry page, and related
tests/scripts. MEDIA and MENFESS were not opened or integrated; both remain
STAGE 0. Rental and source sale remain PLANNING.

## Current implementation

### Registry model and migration

`bot_registry` exists in migration `3f63bd554db9_create_bot_registry.py` and
is represented by `BotRegistry`. It currently stores:

- integer database `id`;
- unique `bot_key`;
- display-like `name`;
- enum `bot_type` limited to `payment` and `media`;
- optional unique `telegram_bot_id` and `username`;
- enum status: `unknown`, `online`, `offline`, `degraded`;
- `is_active`;
- `last_seen_at`;
- `created_at` and `updated_at`.

The schema is a useful operational registry, but it is not yet a complete
generic Contract V1 identity record. It has no environment, integration stage,
version/release, explicit health field, or generic error state.

### API and authority

The `/api/v1/bots` router provides:

- authenticated ADMIN/OWNER list and detail reads;
- OWNER-only create and update;
- OWNER-only audit entries for create/update;
- heartbeat at `/{bot_key}/heartbeat`;
- authenticated monitoring summary.

The heartbeat requires the shared `X-Heartbeat-Secret` and accepts only
`online` or `degraded`. It updates `status` and `last_seen_at`. It does not
write an audit log and does not directly update the operational health table;
health synchronization occurs when the operational health summary is read.

### Effective status and monitoring

`effective_bot_status` derives:

- `unknown` when no heartbeat exists;
- `offline` when `last_seen_at` exceeds
  `settings.bot_offline_after_seconds`;
- otherwise the stored `online` or `degraded` status.

`monitoring_summary` counts total, online, offline, degraded, unknown, active,
and inactive registry rows. Operational monitoring maps active registry rows
to `HealthComponent` records using keys such as `bot:payment`; degraded and
unhealthy states trigger deduplicated operational alerts, and healthy state
resolves the corresponding health alerts.

The Monitor Bot `/bots` command reads this same registry/summary service and
returns credential-free fleet status. It is read-only. The frontend
`frontend/app/admin/bots/page.tsx` provides OWNER edit/toggle controls and
ADMIN/OWNER read access, including last seen and effective status. There is no
separate frontend monitoring dashboard for bot health or alert history.

### Tests and verification surface

Coverage exists indirectly through:

- `test_operations_service.py` for bot-to-health mapping and alert recovery;
- `test_monitor_bot.py` for `/bots`, status output, access control, and
  credential-free replies;
- operational monitoring API/service tests that exercise health summaries;
- manual HTTP scripts under `backend/scripts/` for create, update, detail,
  RBAC, and heartbeat.

There is no focused pytest suite covering the complete Bot Registry CRUD API,
heartbeat authentication/expiry contract, or frontend registry behavior.
The scripts are manual and require a running service; they are not automated
regression tests.

## Contract V1 matrix

| Contract item | Actual implementation | Classification | Audit note |
|---|---|---|---|
| Stable bot ID | Integer `id` plus unique `bot_key` | PARTIAL | Both exist, but the contract does not define which is the cross-system stable identity. |
| Bot type | `BotType.PAYMENT` / `BotType.MEDIA` | PARTIAL | Too narrow for a generic registry; MEDIA is present as a registry type but remains STAGE 0. |
| Display name | `name` | EXISTS | Semantically satisfies display name; naming differs from contract wording. |
| Environment | None | MISSING | No dev/staging/production distinction in registry or API. |
| Integration stage | None | MISSING | Stage remains contract/documentation-only. |
| Version/release | None | MISSING | No reported release or build identity. |
| Status | Stored status plus effective online/offline/degraded calculation | EXISTS | Effective offline is derived from heartbeat age. |
| Heartbeat / last heartbeat | `last_seen_at` and shared-secret heartbeat endpoint | PARTIAL | Behavior exists; field/name and authentication contract are not yet generic. |
| Health | Operational `HealthComponent` projection | PARTIAL | Health is derived in operations, not part of registry response. |
| Active/inactive | `is_active` and summary counts | EXISTS | Inactive rows are skipped by health synchronization. |
| Generic error/alert integration | Health alerts and Monitor Bot alert surfaces | PARTIAL | Alerting is indirect through health components; no registry-level error state or alert reference. |

### Generic foundation vs bot-specific integration

**Generic Web foundation already present:** registry CRUD, effective heartbeat
status, active/inactive flag, operational health projection, alert dedupe and
recovery, RBAC, audit logging for owner mutations, Monitor Bot read-only fleet
summary, and a basic frontend management page.

**Bot-specific or not-yet-ready concerns:** Telegram bot identity details,
shared heartbeat secret provisioning, bot-specific status producers, future
version/release reporting, domain settings/actions, and any reads or writes
against MEDIA or MENFESS data. No MEDIA/MENFESS runtime integration is active.

## Technical debt and concrete risks

1. `last_seen_at` is used for the Contract V1 concept `last_heartbeat_at`.
   This is a naming mismatch that can cause future producers to interpret
   generic observation time differently from heartbeat time.
2. The heartbeat uses one shared configured secret for every bot and has no
   per-bot credential identity, rotation, timestamp, nonce, or replay
   protection. This is acceptable only for the current narrow internal
   foundation and should not be treated as a multi-bot production contract.
3. `bot_type` is a closed enum for payment/media, while the contract is
   generic. Adding every future bot to this enum prematurely would couple the
   registry to bot projects.
4. `environment`, `integration_stage`, and `version/release` are absent, so
   operators cannot distinguish deployment or readiness state from heartbeat
   state.
5. The registry API allows ADMIN reads but OWNER-only mutations; heartbeat
   authentication is separate from user RBAC. The ownership boundary should
   be made explicit before additional control actions are introduced.
6. Bot health synchronization is invoked as a side effect of reading the
   overall operations health summary. There is no independently scheduled
   registry health collector in the inspected surface.
7. Registry create/update and heartbeat code has small maintainability issues,
   including duplicate imports/compact statements. These are cleanup items,
   not reasons to expand the schema now.
8. Existing automated coverage is stronger for monitoring projections than for
   the registry API itself. Manual scripts do not provide CI protection.

## Decision output

### A. MUST HAVE NOW

Only generic foundation work should be considered for the next coding batch:

- define and document the canonical stable identity (`bot_key` versus database
  `id`) without adding bot-specific domain fields;
- add focused automated API/service tests for list/detail, OWNER versus ADMIN
  mutation/read policy, heartbeat authentication, status expiry, inactive
  behavior, and alert projection;
- make the heartbeat/last-seen naming and authentication boundary explicit in
  the contract and API documentation;
- add a small generic release/environment/stage representation only if the
  owner confirms those values are operationally required now. Do not infer
  values from MEDIA/MENFESS.

### B. WAIT FOR BOT READINESS

Defer until the relevant bot reaches its Contract V1 migration-readiness gate:

- MEDIA or MENFESS-specific registry fields, settings, actions, or runtime
  adapters;
- domain statistics/activity modules and bot database access;
- Web-controlled settings or queues for either bot;
- bot-specific version/release producers and migration-owned health semantics;
- production-grade per-bot credential exchange/rotation design.

MEDIA and MENFESS remain STAGE 0 and must not be added as active runtime
integrations by this audit.

### C. DO NOT BUILD

- a second registry per bot;
- direct Web reads/writes of bot databases;
- generic columns for every field listed in the contract;
- a full worker/orchestration platform for heartbeat delivery;
- destructive Monitor Bot commands, automatic retries, or Telegram control
  actions;
- Rental/source-sale implementation;
- production deployment or live Telegram verification.

## Recommended next coding batch

If the owner approves implementation, the smallest safe batch is:

1. add focused automated Bot Registry API/heartbeat regression tests;
2. resolve the canonical identity and `last_heartbeat_at` naming contract;
3. document or minimally harden the current heartbeat authentication boundary;
4. avoid schema expansion until environment/stage/version requirements are
   confirmed by the owner.

This audit does not authorize implementation, migration, MEDIA/MENFESS
integration, deployment, or production readiness claims.
