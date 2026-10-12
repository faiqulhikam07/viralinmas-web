# VIR-WEB-011 — Architecture options and refactor gates (ADR DRAFT)

**Date:** 2026-10-13  
**Status:** PROPOSAL — NOT OWNER-FROZEN / NOT IMPLEMENTATION PERMISSION  
**Repo:** `faiqulhikam07/viralinmas-web`  
**Scope:** WEB modernization, preserve existing PRD behavior. No net-new features.
**Supporting evidence:** [baseline](WEB_REFACTOR_BASELINE_2026-10-13.md), [feature matrix](WEB_REFACTOR_FEATURE_MATRIX_2026-10-13.md), [roadmap](../REFACTOR_ROADMAP.md).

## Decision context

OWNER wants a maintainable long-lived WEB product, updated language(s), organized source, automation-first test operation with minimum manual browser work, and feature freeze until bot contracts and PRDs stabilize. Existing main contains a FastAPI/SQLAlchemy/Alembic API and a Next.js 15/React 19/TypeScript frontend. Payment Bot integration in architecture docs presently assumes shared PostgreSQL writing; this is **not compatible by default** with the future target of WEB-owned data and API/event/read-only integration.

Existing implementation coverage is considerable: admin/auth/RBAC, payment/broadcast/Telegram workers, customer Telegram identity, manual commerce payments, catalog, rental/source entitlement foundation, operations and audit. A simultaneous full rewrite would be high risk.

## Option evaluation (not benchmark results)

| Concern | Keep/refactor FastAPI + Next.js | Go modular core + keep Next.js | Go core + React/Vite new UI |
|---|---|---|---|
| OWNER language modernization | Does not change core language | Achieves new Go core while reusing TS frontend | Achieves Go but entails additional frontend routing/deployment rewrite |
| Existing tested business logic | Lowest immediate port risk | Requires reimplementation and equivalence tests | Requires reimplementation plus public storefront/SSR review |
| Public storefront/SEO | Existing Next.js maintained | Existing Next.js maintained | Must prove SSR/SEO/metadata parity or add separate publishing layer |
| Shared DB contract | Still needs isolation design | Needs isolation design and adapter strategy | Same DB challenge plus more simultaneous changes |
| Test/CI migration | Least new tooling | Go build/test, PostgreSQL integration and contract test suite needed | Same plus new JS bundler/router/UI E2E harness |
| Deployment complexity | Existing infra contracts | Go backend packaging easier in principle; actual runtime cutover must be proven | Potentially more changes to public website hosting |
| Primary risk | Retains Python core against stated modernization preference | High business-domain port effort; must avoid double writer and contract drift | Maximum simultaneous rewrite risk |

**Working recommendation for ADR review:** stage Go modular-monolith core as the architecture candidate, keep React/TypeScript and existing Next.js storefront/UI initially, preserve Python only for clearly justified integration transport. This minimizes simultaneous changes and maintains a staged route for future backend language modernization. **This is not yet an implementation decision**; approval requires the preconditions below and a small proof-of-concept. Do not promise Go is categorically faster or more secure without measurement.

## Recommended domain boundaries inside WEB

`identity-auth` (OWNER/ADMIN/customer sessions, RBAC, re-auth) → `catalog` → `commerce-order` → `commerce-payment` → `entitlement` → `audit` → `operations`. Bot-specific integrations are adapters at an explicitly versioned boundary; no direct new cross-repo/shared-DB writes. Use a modular monolith initially rather than separate microservices until scaling/ops evidence calls for one.

All existing behavioral rules remain acceptance requirements: fail-closed payment settings, idempotency, exactly-once entitlement, immutable order snapshots, review of pending proof after a method is switched OFF, role/ownership isolation, sensitive OWNER re-auth, Telegram auth replay guards, audit, and live-worker boundaries.

## Database strategy (DESIGN ONLY)

1. Keep existing production database and existing Alembic migrations untouched while auditing. A fresh database refers to an **isolated development target**, not a production reset.
2. Identify table owner/writer/reader in current WEB, especially PAYMENT/Telegram/VIP shared tables. Mark each as WEB-native, historical shared-PAYMENT, or UNKNOWN. A model being imported does not alone establish sole ownership.
3. Write a domain-local Go schema from agreed source-of-truth ownership only after model/consumer parity is confirmed. Use a separate migration namespace; never point the candidate Go writer to a live shared DB.
4. Test schema creation with empty isolated PostgreSQL and synthetic fixture records, then independently test backward-compatible API behavior. Write a data transition/cutover/rollback plan when production scope is separately authorized.
5. For identity/session/payment/entitlement, ensure a single writer per aggregate and explicit compatibility adapters. No silent dual writes, bot DB fallback, or one-shot untested mass migration.

## Development account and automated tests

- Username may remain stable (example `dev-owner`), and named fixture roles such as `dev-admin`, `dev-customer` are fine on isolated environments.
- Password/credential source: ignored local env or ephemeral runner secrets; **no bundled working default password**. For test automation, generate deterministic synthetic fixture identities in isolated DB, with values injected per test runtime (not repo/public URL).
- Production must reject development fixture seeds; staging must never rely on reusable public passwords; no bypass of RBAC/re-auth/security even in browser QA.
- Cover unit tests, Go business invariant tests if language migration selected, PostgreSQL transactional/idempotency tests, migration replay/head/drift checks, frontend lint/build, browser E2E using disposable fixture sessions, API negative tests, and contract equivalence.
- Run in executor's isolated environment first. If required runner capability is unavailable, record NOT RUN and hold merge until verified. GitHub Actions failures before jobs = NOT RUN, not source test failures.
- No domain, live Telegram bot, real payment method, production keys or private customer data needed for first audit/architecture/PoC work.

## Preservation, gates, and proposed slices (NOT new Task IDs)

0. Finish `VIR-WEB-011`: verify source-level per-ID matrix, consumer map and runtime schema boundaries; document explicit unresolved contracts.
1. Future isolated DEV/test harness + baseline parity coverage: credential hardening, fixture setup, reproducible test runner and safety checks.
2. Future Go proof-of-concept limited to non-payment, non-production, preferably read-only metadata or health with API parity tests (no simultaneous production traffic).
3. Future core identity/RBAC/session port with negative security tests before live parity; avoid mixing with checkout migration.
4. Future commerce/catalog/order/payment port using synthetic checkout and concurrent PostgreSQL tests. No real payment gateway reactivation.
5. Future frontend modularization of existing Next.js App Router and large CSS/app-shell modules with route parity and responsive automated screenshots.
6. Future bot integration and data ownership changes ONLY after separate canonical bot PRD/contract and OWNER approval.

Each implementation step needs its own existing sequence `VIR-WEB-###` task, explicit checklist coverage, detailed test contract, complete results and guarded main merge. Keep historical Master Checklist IDs unchanged.

## Remaining decisions and prohibitions

- Owner must review proposed Go selection **after** source-level audit and PoC evidence; do not assume the toolchain change is approved solely because Go appears in a roadmap.
- Need actual consumer mapping of old WEB↔PAYMENT schema before choosing migration techniques; no sibling repo inspection without OWNER authorization.
- Frontend keep Next.js for first stage is a recommendation, not a ban on switching to Vite later if evidence warrants.
- No domain/DNS config needed now; no login credential request, live provider, VPS, production or staging mutation.
- This ADR and source matrix are documentation evidence only. **Automated tests: NOT RUN**, backend/Go compile: NOT RUN, frontend build/lint: NOT RUN, DB migration/restore: NOT RUN, browser QA: NOT RUN.
