# VIR-WEB-011 — Deep Contract Trace and Migration Risk Audit

**Date:** 2026-10-13  
**Repository:** `faiqulhikam07/viralinmas-web`  
**Code baseline inspected:** `129b7b27326075f3e5e57befe69649c56720c67b` (documentation-only HEAD; source same as preceding baseline).  
**Status:** Source-reviewed selective critical paths; NOT a full static analysis of every route or a runtime verification.  
**Safety:** No application source edits; no credentials, DB or VPS access; no sibling repo inspected; no feature additions.

## 1. Evidence classification

- **SOURCE CONFIRMED:** explicit function/route, guards, model, transaction behavior visible in specified code paths.
- **TEST CASE EXISTS:** source test assertion/test function name exists; no test execution implied.
- **INFERRED RISK / REQUIREMENT:** engineering gate drawn from code structure, not a demonstrated vulnerability, performance bottleneck, or failed test.
- **UNKNOWN:** needs deeper call-site/consumer map, actual execution, contract or OWNER decision.
- Master Checklist status remains the product ledger truth; `DONE` does not equal production deployed. See [per-ID structural matrix](WEB_REFACTOR_FEATURE_MATRIX_2026-10-13.md), which maps filenames and does **not** prove parity.

## 2. Critical code paths verified

| Master IDs | Source-confirmed functional boundary | Existing code evidence | Test-file evidence (existence only) | Preservation requirement |
|---|---|---|---|---|
| AUTH-008 | Admin/OWNER route authorization | `backend/app/auth/rbac.py`: `require_owner`, `require_permission`, `require_admin_or_owner`; permission lookup from DB on each admin read | `backend/tests/test_admin_permissions.py`, `test_admin_permission_coverage.py` | Fail-closed unknown roles and routes; OWNER-only mutations and explicit ADMIN grants |
| AUTH-009/010 | DB-backed login throttle and sensitive fresh OWNER-password check | `backend/app/services/auth_service.py`: `acquire_login_rate_limit_locks` uses PG transaction advisory locks; `verify_sensitive_action_password` has separate namespaced throttle; `backend/app/auth/reauth.py`: `require_fresh_owner_password` | `test_sensitive_reauth_coverage.py`, `test_auth_rate_limit_postgres.py` | Prove lock/throttle concurrency, proof before target reads, sanitized audit payload and error response |
| AUTH-011, COM-013/014 | Customer Telegram identity proof → challenge verification → single-use session exchange | `backend/app/services/customer_telegram_proof_service.py`: proof key ID, signed HMAC, timestamp-skew and replay-event identity; `backend/app/services/customer_telegram_login_service.py`: challenge hash, row locking, request verify/exchange | `test_customer_telegram_login_security.py`, `test_customer_telegram_login_security_postgres.py` | No browser-selected Telegram user identity; preserve single-use, replay, rate limits, session and ownership guards |
| COM-006 | Commerce order server-priced snapshot/idempotency | `backend/app/services/commerce_order_service.py`: stable request fingerprint, order idempotency and locked order transitions; `backend/app/services/public_checkout_service.py`: active product/plan/offer resolution, server price, scoped request IDs | `test_commerce_order_api.py`, `test_public_checkout.py` | Immutable historical snapshot, customer identity scope, no duplicate order/payment on retry |
| COM-007 | Global QRIS/DANA OWNER toggle and new-checkout gate | `backend/app/api/v1/commerce_global_payment_settings.py`: OWNER + fresh password + `UBAH` and reason; `backend/app/services/commerce_global_payment_settings_service.py`: singleton settings, allowlist/instruction validation, `with_for_update(read=True)` and audit; migration `c19d5e7a2b40` inserts false/false | `test_commerce_manual_payment.py`, `test_sensitive_reauth_coverage.py`, `test_commerce_manual_payment_postgres.py` | New checkout is fail-closed when method OFF; existing payment review continues; avoid race with OWNER switch-off |
| COM-007 | Manual proof + guarded OWNER decision | `backend/app/services/commerce_manual_payment_service.py`: 2-MB PNG/JPEG/PDF validation, private proof, order→payment→evidence lock order, `decide` sets PAID then calls canonical sync and entitlement materialization in one DB transaction; `backend/app/api/v1/commerce_manual_payments.py`: OWNER + reauth on approve/reject | `test_commerce_manual_payment.py`, opt-in `test_commerce_manual_payment_postgres.py` | Preserve audit, lock order, payment status, review state, single entitlement under double-approve |
| COM-008–010 PARKIR | Existing DOKU sandbox/notification code exists but provider rollout remains parked | `backend/app/api/v1/public_checkout.py`: explicit provider enable + sandbox mode + DOKU provider; `commerce_webhooks.py`: webhook flag, config/signature gate, body bound; `commerce_payment_webhook_service.py`: provider/money/reference equality, unique event replay and one canonical PAID transition | `test_public_checkout.py`, `test_commerce_payment_webhook_postgres.py` | Preserve inactive compatibility and tests; **do not** activate gateway/webhooks/credentials/real-money E2E as part of refactor |
| COM-011 | Source entitlement after canonical PAID | `backend/app/services/commerce_entitlement_service.py` calls `grant_paid_source_entitlements`; `backend/app/services/source_delivery_service.py` locks PAID order/payment and verifies release/customer relationships | `test_source_delivery_entitlement.py`, opt-in `test_source_delivery_entitlement_postgres.py` | One purchased source entitlement per valid order item; ownership checks, no cross-customer downloads; final artifact delivery still deferred |
| COM-012, RENT-002A | Time-bounded rental entitlement and canonical instance relationships | `backend/app/services/rental_entitlement_service.py`: order PAID guard, exactly one paid payment, grant with DB locking | `test_rental_entitlement.py`, opt-in `test_rental_entitlement_postgres.py`; instance link tests | Preserve paid-time duration and concurrency; never treat rental provisioning PARKIR as implemented |
| PAY-001–023 subset (legacy bot ops) | WEB read/write of Payment Bot data plus Telegram worker outbox | `backend/app/api/v1/payment.py`: transaction/user/package views; `backend/app/services/payment_transaction_worker_service.py`: transaction claim/finalization; `payment_membership_write_service.py`: membership mutations; `telegram_worker_service.py`: `skip_locked=True` | `test_payment_b11_postgres.py`, `test_payment_membership_worker_postgres.py`, `test_broadcast_pay023_channel_group.py` | Preserve existing bot-facing behavior until source-of-truth/write ownership and canonical bot API contracts defined |

### Manual Commerce transition trace (SOURCE CONFIRMED)

`frontend/app/admin/payments/settings/page.tsx` → `frontend/lib/commerce-global-payment-settings.ts` → `PUT /api/v1/commerce/payment-methods` → OWNER + fresh password → singleton validation/row lock + AuditLog → DB.

`frontend/app/checkout/[productSlug]/page.tsx` → `frontend/lib/public-checkout.ts` → `GET /api/v1/checkout/manual-methods` → active offer + allowed method status → `POST /api/v1/checkout/manual` → `create_manual_checkout` → order/payment + evidence record.

Customer proof → `POST /api/v1/customer/payments/{reference}/proof` → private bytes validated and stored; OWNER review → `POST /api/v1/commerce/manual-payments/{reference}/approve` → reauth → ordered row locks → payment `PAID` → `synchronize_order_from_verified_payment` → `materialize_paid_commerce_entitlements` (source and rental) → audit + one DB commit.

`CommerceManualPayment.proof_content` uses a `LargeBinary` column for bounded 2-MB proof. This is **different from** large video storage, which roadmap prohibits in PostgreSQL. Do not delete proof schema merely because object/file storage is a future candidate.

### Provider webhook trace (PARKIR; SOURCE CONFIRMED)

`POST /api/v1/commerce/webhooks/doku` (actual API prefix per router) is gated by `doku_webhook_enabled`; disabled returns 404. When enabled with full config, the handler verifies DOKU signature outside the canonical service. `process_provider_webhook` checks provider, reference, amount and currency, records unique provider event, and then applies PAID+entitlements only for accepted state. **This verifies guarded code structure, not that live provider integration is authorized or ready.** Do not enable or move to production.

### Current frontend implications (SOURCE CONFIRMED)

`frontend/app/checkout/[productSlug]/page.tsx` shows manual buttons only if `manualMethods` includes QRIS/DANA and saves a per-product/offer request ID in `sessionStorage`. Function accepts DOKU symbol but current visible actions in the reviewed section render manual methods; do not infer gateway availability from symbol presence. Server always validates offer and method.

`frontend/app/admin/payment/membership-management/page.tsx` has about **2,272 lines** and many intertwined UI states and mutation helpers. `frontend/components/app-shell.tsx` has **1,137 lines**, including navigation/permission gating; `frontend/app/globals.css` is about 65KB. These are modularization candidates, **not demonstrated defects**. Preserve navigational permission and mobile behavior when splitting them.

## 3. Database ownership and migration gates

`docs/architecture/ARCHITECTURE.md`, `docs/architecture/DEPLOYMENT.md`, `docs/architecture/DATABASE.md` and deploy env examples describe existing Web/API and Payment Bot connections to **the same PostgreSQL database**. WEB source contains both `PaymentTransaction` (table `transactions`) and `CommerceOrder`/`CommercePayment` (tables `commerce_orders`/`commerce_payments`), plus VIP/membership, support and Telegram outbox models. These are **distinct business aggregates**, not duplicates to merge.

Preliminary ownership matrix:

| Aggregate | Tracked model/table | Ownership state for new architecture |
|---|---|---|
| WEB customer identity | `Customer`, `CustomerSession`, login challenge/proof | WEB-native candidate; check all consumers |
| WEB catalog/offer/order/payment | `Product`, `ProductPlan`, `ProductOffer`, `CommerceOrder`, `CommercePayment` | WEB-native candidate; preserve IDs/constraints |
| WEB manual proof/payment toggle | `CommerceManualPayment`, `CommerceManualMethodSettings` | WEB-native candidate; preserve singleton/false defaults |
| WEB purchase/source/rental entitlements | `CommercePurchase`, `SourceDeliveryEntitlement`, `RentalEntitlement` | WEB-native candidate; preserve provider-neutral PAID chain |
| PAYMENT Bot membership/transaction | `PaymentUser`, `PaymentTransaction`, `VipPackage`, `VipEntitlement`, `PaymentSettings` | **Historically shared**; actual current canonical writer/consumer UNKNOWN without approved bot-contract audit |
| Telegram Payment outbox/runtime | `TelegramAction`, `PaymentRuntimeState` and worker services | **Historically shared**; do not port to Go or detach until lifecycle/worker contract proven |
| Monitoring/backup/admin | Operations/auth models | WEB runtime models today; target ownership and deploy plan must be explicit |

**High-priority architecture decision:** Do not assume direct SQL/API parity is enough to replace shared WEB↔PAYMENT mutations. The new plan requires explicit table-by-table writers, readers, authoritative events/IDs, idempotency and recovery. No double writer. Until agreed, the production arrangement remains unchanged.

## 4. Automated tests present, but opt-in concurrency coverage matters

Existing `.github/workflows/ci.yml` defines Python 3.12, PostgreSQL 17, frontend Node 22, `pytest -q`, one opt-in manual-payment PG race test, migrations/head/drift, frontend `npm ci`, `npm run lint`, `npm run build`. These workflow definitions do NOT prove today's execution.

Important explicit opt-in flags identified **in test source**:

| Required contract for future refactor batch | Exact relevant test | Opt-in environment |
|---|---|---|
| Manual Commerce approval exactly once | `test_commerce_manual_payment_postgres.py` | `COMMERCE_MANUAL_POSTGRES_TEST=1` |
| Telegram login concurrent challenge/proof/session exchange | `test_customer_telegram_login_security_postgres.py` | `AUTH011_CUSTOMER_LOGIN_PG_TEST=1` |
| Source delivery entitlement concurrent grant/relational integrity | `test_source_delivery_entitlement_postgres.py` | `SOURCE_DELIVERY_POSTGRES_TEST=1` |
| Rental grant and customer boundaries | `test_rental_entitlement_postgres.py` | `RENTAL_ENTITLEMENT_POSTGRES_TEST=1` |
| Provider-notification duplicate/concurrent PAID transitions (parked code regression only) | `test_commerce_payment_webhook_postgres.py` | `COMMERCE_PAYMENT_WEBHOOK_POSTGRES_TEST=1` |
| Transaction worker exactly-once claim | `test_payment_b11_postgres.py` | `B11_POSTGRES_TEST=1` |

`test_auth_rate_limit_postgres.py` additionally checks concurrency under APP_ENV=test and safe DB identity. **Do not enable every PG integration test indiscriminately** on a shared database; use ephemeral localhost PostgreSQL, explicit `APP_ENV=test`, isolated schema/data, and relevant guarded opt-in groups. For a Go port create equivalent Go concurrency/security tests, not merely run original Python suite against unmodified legacy code.

**NOT RUN during this audit:** backend tests, opt-in PostgreSQL tests, frontend lint/build, E2E browser, migration, runtime or production smoke. No fresh test pass claims.

## 5. Risk register (priority is migration impact, NOT vulnerability score)

| Migration risk | Priority | Evidence | Required gate before source implementation |
|---|---|---|---|
| Historical shared WEB↔PAYMENT writer/worker and table ownership | P0 / BLOCKING | Existing models, worker services, database/deploy docs | Explicit per-table writer/read contract, rollback and safe no-double-write transition |
| Reimplementing auth/sessions/OWNER reauth/Telegram identity in Go | P0 / BLOCKING for identity port | Auth services, HMAC proof/replay, advisory locking | Equivalent failure-mode, security, concurrency and customer ownership tests |
| Payment PAID/entitlement idempotency/concurrency | P0 / BLOCKING for commerce port | Manual payment and webhook services; DB locks; opt-in PG tests | Transaction invariants/DB constraints and race testing on disposable PostgreSQL |
| Ambiguous/default dev seed password safety | P1 | `backend/scripts/seed_dev_owner.py` has fallback credentials, production-mode rejection | Remove usable default for any public/staging build; make env-injected stable test identities, no credential commits |
| Very large frontend/payment modules | P2 | 2,272-line membership page, 1,137-line app-shell | Route/permission/accessibility/mobile parity; extraction batches with frontend lint/build and E2E |
| Replacing Next.js with Vite and public routing/SEO | P2 | Public storefront App Router + redirects/current deployment | Prove need; preserve SSR/SEO/route metadata, avoid 2 major rewrites simultaneously |
| Old Alembic migrations / historical data | P1 | Models/migrations and original PG constraints | Empty disposable PG replay, inspect schema drift and downgrade/rollback before any new migration |

## 6. Refactor sequence recommendation — no new execution tasks created here

1. Complete the per-ID function/DB consumer map and lock boundary of legacy Payment Bot tables/worker processes; preserve all IDs/status.
2. Turn critical invariants into a contract test matrix, including guarded opt-in PostgreSQL suites, to establish a measurable pre-refactor baseline.
3. Evaluate Go modular monolith with one isolated read-only POC and identical API/security error semantics; retain existing Next.js/React initially.
4. Implement DEV-only test fixture contract and safe, consistent test accounts without bundled password/default public account.
5. Port modules in small vertical slices: identity/security, catalog/order, payment/entitlement, UI modularization, only when acceptance and isolated tests are runnable. Order may change when dependencies are confirmed.
6. Integrate sibling bots **later**, only after OWNER-provided PRD and canonical contracts. Do not read, modify or deploy sibling repos as part of WEB audit.

## 7. Remaining unknowns

- **No exhaustive function/endpoint consumer inspection** across all 120 Master Checklist IDs; the previous matrix is structural only. This report upgrades selectively reviewed critical paths to SOURCE CONFIRMED, not all rows.
- **No independent confirmation of latest Payment Bot DB schema/API or current production topology** (sibling repo access and VPS prohibited for this task).
- **No actual runtime measurement** to prove Go's superiority or a Next.js-vs-Vite decision.
- **No actual test results** in this audit.
- Refactor `VIR-WEB-011` remains PROSES until comprehensive feature trace, boundary matrix and ADR decision gates are completed.

## Canonical references

- `docs/prd/VIRALINMAS_MASTER_PRD.md`
- `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`
- `docs/architecture/ARCHITECTURE.md`
- `docs/architecture/DATABASE.md`
- `docs/REFACTOR_ROADMAP.md`
- `docs/CURRENT_TASK.md`
- [Notion task](https://app.notion.com/p/3f70dbada16f8191b372f22739ec794b)

## 8. Direct WEB writers to historical Payment Bot aggregates (SOURCE CONFIRMED)

This is the strongest concrete coupling discovered during the second audit pass. These are **active code paths** in WEB source—not merely schema/model names, although no live runtime was examined.

| WEB operation / checklist group | Source function and concrete mutation | Data affected | Migration implication |
|---|---|---|---|
| Create VIP package — PAY-006/007 | `backend/app/services/payment_package_write_service.py`, `create_package` (around lines 140–203) creates `VipPackage` with `db.add`, `db.flush`, AuditLog and `db.commit` | `vip_packages` + `audit_logs` | WEB code is a real writer of Payment Bot package metadata; replacing with read-only SQL would break existing manage-create flow |
| Create promo — PAY-012 | `backend/app/services/payment_promo_management_service.py`, `create_payment_promo` (lines 70–115) inserts `Promo` and AuditLog in one transaction | Promo and audit tables | Must preserve lifecycle/quota/uniqueness and ownership when adapting to bot API |
| Transaction approve/reject queue — PAY-003/004/005 | `backend/app/services/payment_transaction_decision_service.py`, `queue_transaction_decision` (lines 188–280) locks PaymentTransaction context, checks blockers, then uses `enqueue_telegram_action` and commits audit | `transactions` read, `telegram_actions` write, `audit_logs` write | WEB↔worker reliability, payload contract version=2, idempotency and staging/production gating require explicit API/event replacement |
| Membership revoke — PAY-009 | `backend/app/services/payment_membership_write_service.py`, `revoke_membership` (lines 78–172) row-locks `VipEntitlement` and `MemberLink`, mutates their status, and enqueues Payment membership action | `vip_entitlements`, `member_links`, Telegram outbox | Requires atomic coordination; migration cannot split DB without defining one authoritative writer and durable command/ack |
| Membership restore — PAY-009/016 related workflow | Same service `restore_membership` (around lines 295–385) reads blocklist, locks historical entitlement/link rows and evaluates revive/expiry logic | VIP entitlements/member links and blocklist | Preserve current blocklist, expiry and legacy member access invariants |

### Confirmed dependency chain

`WEB frontend admin pages` → `WEB FastAPI Payment endpoints` → `WEB Payment service DB writes` → `shared historical Payment models/TelegramAction outbox` → `Payment-specific worker execution`.

**Consequence:** A proposed Go core must not become a second writer of these entities while legacy FastAPI or Payment Bot processes can also write them. A straight SQL table clone or rewritten Go CRUD would preserve superficial routes but could break transaction finalization, membership permissions and Telegram delivery.

**Proposed separation design (not approved):**
1. Explicitly inventory read/write operations per Payment aggregate in WEB and compare to the latest *approved* Payment Bot API contract when available.
2. Define an anti-corruption / compatibility adapter interface inside WEB that preserves existing response DTO, RBAC, OWNER re-auth, idempotency keys, audit requirements and error mappings.
3. Keep the existing trusted writer unchanged during initial frontend and WEB-native refactor slices. Do not perform new cross-DB writes or create dual writers.
4. After integration ownership decision, move one Payment operation at a time to a bot-owned authenticated command/API or guaranteed delivery event, with controlled idempotent acknowledgments, reconciliation and rollback.
5. Test the entire lifecycle (database state + TelegramAction enqueue + actual simulated worker effect) in fake/isolated environments. Don't validate just HTTP 200.

**Unknowns:** The newest Payment Bot repository's canonical schema and actual active production worker/writer composition were **not** inspected (repo lock + no VPS). Source-confirmed direct writes are not proof that production is currently performing them. Do not claim safe DB independence or completed separation.

