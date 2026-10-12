# WEB Refactor — Initial Baseline Audit (VIR-WEB-011)

**Date:** 2026-10-13  
**Task:** VIR-WEB-011 — PROSES (audit/planning only)  
**Repository:** `faiqulhikam07/viralinmas-web`  
**Audited GitHub main:** `5f3e790d3c81e4fcfe5545fcfd52f61611eb3bff` (state before audit-only documentation commits)  
**Mode:** repository read-only analysis; this file and `docs/CURRENT_TASK.md` are administrative documentation only.  
**Implementation:** NOT STARTED. **Test execution:** NOT RUN.

## OWNER scope freeze

- Long-term modernization of WEB languages, codebase structure, source organization, database ownership, and automated testability.
- **Feature freeze** for this refactor: no new business feature, no removal of an existing feature without proven dead consumer / deliberate OWNER decision. Preserve existing PRD and Master Checklist individual IDs, status and history.
- Existing `DONE` means implementation as documented in repository; it does not prove current production deployment. Existing `PLAN` and `PARKIR` remain untouched.
- No new Master Checklist/Product Area IDs. Refactor execution uses continuing `VIR-WEB-###` task IDs, one safely testable batch at a time, synced to Notion.
- Domain/DNS and all live credentials/configuration are postponed. No production, staging, VPS, sibling-repo, bot, provider or shared-DB mutation.

## Audit evidence: repository shape

From the GitHub recursive `main` tree (not a locally executed build):

| Area | Observed files | Notes |
|---|---:|---|
| Entire repository | 665 | Git tree is not truncated |
| `backend/app/api/` | 44 | API routers, numerous PAYMENT endpoints |
| `backend/app/models/` | 45 | WEB/Commerce plus legacy PAYMENT tables |
| `backend/app/schemas/` | 40 | DTO and API schema definitions |
| `backend/app/services/` | 75 | Domain services, workers, integrations |
| `backend/migrations/` | 52 | Includes Alembic environment/template |
| `backend/tests/` | 136 | Includes tests/helpers; not all necessarily pytest tests |
| `frontend/app/` | 79 | Next.js App Router routes, layout and globals.css |
| `frontend/lib/` | 28 | Client utilities/API modules |

Observed stack: Python 3.12 test baseline with FastAPI + SQLAlchemy + psycopg + Alembic + pytest; Next.js 15, React 19, TypeScript; PostgreSQL database. GitHub Actions CI uses Python 3.12, Node 22, disposable PostgreSQL 17, backend pytest/migration checks and frontend lint/build. This describes tracked configuration, not a successful run today.

Oversized **review candidates** by file size (not a claim of defects or automatic deletion):

- `frontend/app/globals.css` ~65 KB
- `frontend/app/admin/payment/membership-management/page.tsx` ~53 KB
- `frontend/components/app-shell.tsx` ~41 KB
- `frontend/app/admin/payment/users/[user_id]/page.tsx` ~42 KB
- `backend/app/services/backup_service.py` ~47 KB
- `backend/app/services/payment_transaction_worker_service.py` ~43 KB
- `frontend/app/admin/payment/page.tsx` ~33 KB

## Existing functionality — preservation scope

Follow `docs/prd/VIRALINMAS_MASTER_PRD.md` + `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` for item-by-item truth. Baseline groups visible in repository:

1. PUBLIC: storefront, product catalog/detail, pricing, demo and public pages.
2. CUSTOMER: Telegram identity/session, customer dashboard, order/payment history, commerce entitlement foundation.
3. OWNER/ADMIN: auth, permissions, audit, Payment management, transaction, package, promo, broadcast, support, monitoring.
4. COMMERCE: product/plan/capability/offer, order/payment, manual QRIS/DANA, private proof, guarded OWNER approval, canonical entitlement and global WEB payment-method settings.
5. OPERATIONS: health, alert, incidents, backups, restore drill and monitoring foundation.
6. RENTAL/SOURCE: preserve current foundation and all intentionally PARKIR unfinished capabilities. Do not silently make these live.

This group-level inventory is **not yet a complete per-ID source parity mapping**. Each ID must be mapped to routes/services/schema/migrations/tests before port/removal work. Bot latest-feature parity is outside this WEB-only audit until a canonical bot PRD/API contract is explicitly supplied.

## Initial classification — provisional, not permission to remove

| Class | Initial candidates | Gate |
|---|---|---|
| KEEP | All validated public, customer, owner/security, commerce and operations behavior already in PRD | Reproduce behavior and security checks in new implementation |
| REFACTOR/PORT | Large app-shell, CSS and payment page modules; API/service layering; bounded context separation; DEV testing harness | Select slices from dependency/consumer map; keep functionality |
| PARKIR | Real payment gateway, final rental provisioning/source sale delivery, speculative MEDIA/MENFESS/AUTOPOST integration | No implementation without a new OWNER decision and canonical contract |
| REMOVE | **None approved** | Must establish dead code/consumer, migration impact, test proof and OWNER decision first |

## Risk and decision register

### R1 — Shared database contract conflicts with candidate domain isolation

`docs/architecture/ARCHITECTURE.md` and `docs/architecture/DEPLOYMENT.md` describe a historical WEB ↔ PAYMENT shared PostgreSQL / same database URL contract. The new refactor roadmap favors WEB-owned data and API/event/read-only integration, with no new shared writers. **This is an architectural migration**, not a safe cleanup. Preserve compatibility until consumer, writer, authority, schema ownership, synchronization, backfill/rollback and double-writer risks are explicitly resolved. No sibling repo reads/changes were performed during this audit.

### R2 — Language and frontend decisions not yet approved

Go core is a **candidate**, not adopted technology. Compare Go vs existing FastAPI for auth/RBAC/session/commerce invariants, test migration effort, maintainability and hosting/reliability. React/TypeScript remains preferred but choose Next.js vs Vite using actual SSR/SEO storefront requirements and dashboard constraints. PostgreSQL remains candidate relational store; no automatic migration of any live database.

### R3 — Development test access and credential policy

`backend/scripts/seed_dev_owner.py` already supports `DEV_OWNER_USERNAME`/`DEV_OWNER_PASSWORD` and rejects `APP_ENV=production`; current implementation also includes a known fallback password in source. This is a **candidate hardening change**, not a production credential. Target next implementation batch: stable nonproduction test username (for example `dev-owner`), a non-committed password managed by ignored local/test configuration, explicit environment separation and fail-closed defaults. Never ship public/staging/prod fixed shared credentials or bypass re-auth/RBAC/CSRF. Use synthetic users and fixtures, not the owner's real Telegram or payment credentials.

### R4 — Testing constraints

Automation-first: backend focused + proportional/full regression, PostgreSQL/Alembic on disposable DB, frontend lint/build, browser E2E on isolated fixtures where needed. Existing `.github/workflows/ci.yml` defines expected checks, but **no test was executed during this baseline audit**. Do not call current CI green or assume runner availability. For source changes, retain exact candidate SHA and hold merge when mandatory tests are NOT RUN.

### R5 — Legacy runtime and migration assumptions

Old frontend redirects, PAYMENT API/routes, schema and migration history, `deploy/` scripts, and Netlify/VPS split docs are compatibility dependencies until verified. Source-complete is not deployment. Do not hard-delete migrations or move DB/worker processes as a side effect of code style cleanup.

## Proposed execution sequence (planning only, not implementation tasks)

1. Finish feature-ID-to-source/test/consumer matrix and mark uncertain contracts.
2. Write an Architecture Decision Record (Go or FastAPI; Next or Vite; PostgreSQL ownership, DB migration/recovery, service/API boundaries).
3. Establish isolated DEV fixture/test contract and reproducible local/CI runner, avoiding owner-supplied credentials.
4. On formal task approval, refactor one vertical slice at a time with behavior/negative/security regression and documentation sync.
5. Preserve legacy WEB–PAYMENT compatibility until the newest bot contract is approved; integrate other bots only after OWNER PRD.

## Next evidence needed to close VIR-WEB-011

- Exhaustive per-existing-ID feature parity map to concrete frontend/backend paths and tests.
- Route/API schema and dependency/call-site map for any proposed REMOVE candidate.
- Comparison/decision record with explicit migration/backward-compatibility and rollback plan.
- Specific automated testing matrix for the first refactor implementation batch, including runner availability.
- Sync GitHub `docs/CURRENT_TASK.md` ↔ Notion task state and mark DONE only after audit acceptance is evidenced.

## Canonical sources

- [WEB Refactor Roadmap](../REFACTOR_ROADMAP.md)
- [Portfolio Refactor Roadmap](../VIRALINMAS_REFACTOR_ROADMAP.md)
- [Master PRD](../prd/VIRALINMAS_MASTER_PRD.md)
- [Master Checklist](../prd/VIRALINMAS_MASTER_CHECKLIST.md)
- [Current Task](../CURRENT_TASK.md)
- [Architecture](../architecture/ARCHITECTURE.md)
- [Deployment](../architecture/DEPLOYMENT.md)
- [Design](../design/DESIGN.md)
- [Notion VIR-WEB-011](https://app.notion.com/p/3f70dbada16f8191b372f22739ec794b)
