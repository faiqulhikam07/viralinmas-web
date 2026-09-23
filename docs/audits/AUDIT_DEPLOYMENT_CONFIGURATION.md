# AUDIT — Deployment Configuration

**Date:** 2026-09-24  
**Scope:** Deployment preparation artifacts (env templates, Nginx configs, PM2 ecosystem, Netlify config, deploy scripts, and architecture docs) for the public-commerce split (`viralinmas.biz.id` Netlify storefront + `api.viralinmas.biz.id` VPS API) and legacy full-VPS same-origin model.  
**Status:** PREPARATION-ONLY — no production runtime was inspected or modified. This audit validates documented intent and code-level consistency only.  
**Evidence:** All findings are REPOSITORY-sourced (Git-tracked files). No VPS/PostgreSQL/Telegram access was performed. `test_public_commerce_split_deployment.py` (5 tests) PASS.

## Files audited

| File | Purpose |
|---|---|
| `deploy/production.env.example` | Legacy full-VPS production env template (same-origin frontend + API + bot on one domain) |
| `deploy/split-backend.env.example` | New split-deployment API-only backend env template |
| `deploy/nginx/viralinmas.biz.id.conf` + `.bootstrap.conf` | Legacy HTTPS reverse proxy (frontend + API same-origin) |
| `deploy/nginx/api.viralinmas.biz.id.conf` + `.bootstrap.conf` | Split API-only HTTPS reverse proxy |
| `deploy/pm2/ecosystem.config.js` | PM2 process definitions |
| `deploy/scripts/deploy-production.sh` | Main production deploy script (legacy model) |
| `deploy/scripts/preflight-production.sh` + `production-common.sh` | Preflight validation + env loading |
| `deploy/scripts/setup-vps-services.sh` | Nginx + TLS bootstrap |
| `deploy/scripts/reload-nginx-after-renewal.sh` | Certbot renewal hook |
| `netlify.toml` | Netlify Next.js build config |
| `docs/architecture/PUBLIC_COMMERCE_SPLIT.md` | Split architecture documentation |
| `docs/architecture/DEPLOYMENT.md` | Deployment boundary + safe sequence |
| `backend/app/core/config.py` | Pydantic Settings field definitions |
| `backend/.env.example` | Local development env template |
| `frontend/next.config.ts` | Next.js build-time route/security guards |
| `backend/tests/test_public_commerce_split_deployment.py` | Deployment contract tests |

## Findings

### 1. DOC/CODED-RUNBOOK CONFLICT (pre-existing, documented)

- **Location:** `docs/architecture/DEPLOYMENT.md:24-25`
- **Issue:** The deploy scripts (`deploy/scripts/production-common.sh:8`) default `SHARED_ENV` to `/root/viralinmas/shared/web.env`, but the owner context (latest) uses `/root/viralinmas/shared/payment.env` for the Payment Bot runtime. The script sources this file to load `TOKEN`, `OWNER_IDS`, `TELEGRAM_PAYMENT_BOT_TOKEN`, etc.
- **Evidence:** `INFRASTRUCTURE_CURRENT.md:30-40` confirms Payment production uses `shared/payment.env`; `production.env.example:8` and `production-common.sh:8` reference `shared/web.env`.
- **Severity:** HIGH — a mis-sourced env file would load the wrong (or empty) credentials and cause deployment failure or silent misconfiguration.
- **Recommendation:** Resolve explicitly per `DEPLOYMENT.md` guidance before any production run. Options: (a) rename/symlink `payment.env` → `web.env`, (b) update `SHARED_ENV` default in `production-common.sh`, or (c) source both. Owner decision required.

### 2. Env template gap — `split-backend.env.example` missing vars

- **Location:** `deploy/split-backend.env.example`
- **Issue:** The split-backend template is API-only (no frontend, no Payment Bot) but omits several variables that `backend/.env.example` and `production.env.example` define:
  - `EXPIRY_NOTIFICATIONS_ENABLED` (referenced in `production-common.sh:133`)
  - `MONITOR_BOT_NOTIFY_ENABLED` (referenced in `config.py:200`)
  - `BOT_HEARTBEAT_SECRET` (present), `TELEGRAM_PAYMENT_EXPECTED_BOT_ID` (MISSING)
  - Legacy same-origin vars (`PAYMENT_DATABASE_URL`, `SHARED_DATABASE_URL`, `PAYMENT_STORAGE_BACKEND`, `TOKEN`, `OWNER_IDS`)

- **Context:** The split API is intentionally API-only — Payment Bot runs separately from SumoPod with `payment.env`, and the Netlify frontend is static. The `PUBLIC_COMMERCE_SPLIT.md:142-150` fail-closed gates list the relevant vars and are correct. However, `split-backend.env.example` does not explicitly document that it is API-only and does not cover legacy Payment Bot operator vars.
- **Severity:** LOW — the template is intentionally scoped, but the intent is not explicitly documented within the file or the architecture doc.
- **Recommendation:** Add a header comment to `split-backend.env.example` stating it covers API-only vars and that Payment Bot operator vars (`TOKEN`, `OWNER_IDS`, etc.) are managed in the Payment Bot's own `payment.env` on SumoPod.

### 3. Nginx `api.viralinmas.biz.id.conf` — ambiguous `location = /` block

- **Location:** `deploy/nginx/api.viralinmas.biz.id.conf:40-50`
- **Issue:** The HTTPS server block contains:
  1. `location = /` → proxies `127.0.0.1:8000` (exact match for root only)
  2. `location /api/` → proxies `127.0.0.1:8000`
  3. `location /` → returns `404` (catch-all)

  The exact-match `location = /` proxies root `/` but any other top-level path (e.g. `/health` or static assets) hits the catch-all `404`. The intent appears to be that only `/api/` is publicly exposed, making `location = /` either redundant (should be 404) or a leftover from the legacy config. The health endpoint at `/api/v1/health` is covered by `location /api/`, so this is not a functional blocker, but it is ambiguous.
- **Severity:** LOW — functional but unclear. If root `/` is intended to return 404 (API-only), the exact-match block should be removed or changed to `return 404`.
- **Recommendation:** Clarify intent: remove `location = /` or document why root is proxied.

### 4. PM2 ecosystem — workers not defined

- **Location:** `deploy/pm2/ecosystem.config.js`
- **Issue:** PM2 defines only three processes: `viralinmas-api`, `viralinmas-web`, `payment-bot`. Transaction/membership/broadcast/expiry/monitor workers are **not** PM2 entries.
- **Evidence:** `deploy/README.md:103-105` and `DEPLOYMENT.md:54-57` explicitly state this is intentional — those workers require explicit owner authorization and are not active processes by inference.
- **Severity:** NONE (informational) — correctly documented.
- **Recommendation:** No action needed.

### 5. `production.env.example` vs `config.py` field parity

- **Issue:** `production.env.example` is missing `CSRF_ALLOWED_ORIGINS` (config.py:209) and `MONITOR_BOT_NOTIFY_ENABLED` (config.py:200) that are in `backend/.env.example`. For the legacy same-origin model, `CSRF_ALLOWED_ORIGINS` defaults to empty → `frontend_origin` is used (single allowed origin), which is correct for same-origin. `MONITOR_BOT_NOTIFY_ENABLED` is for the Monitor Bot which runs via `scripts/run_monitor_bot.py` (not PM2).
- **Severity:** LOW — acceptable defaults, but `MONITOR_BOT_NOTIFY_ENABLED` is missing from the production template with no explicit note that Monitor Bot runs as a separate script.
- **Recommendation:** Add `MONITOR_BOT_NOTIFY_ENABLED=false` to `production.env.example` for completeness, or document that Monitor Bot runs out-of-band.

### 6. Test coverage gaps

- **Issue:** `test_public_commerce_split_deployment.py` validates the netlify.toml, next.config.ts, public-shell.tsx, nginx config, and env template content — but does **not** validate:
  - The env-file-to-pydantic-Settings field name mapping (e.g., `DOKU_WEBHOOK_ENABLED` → `doku_webhook_enabled`)
  - The nginx block semantics (the ambiguous `location = /` in finding #3)
  - The deploy script logic (`deploy-production.sh`, `preflight-production.sh`)
  - The `web.env` vs `payment.env` conflict (finding #1)
- **Severity:** LOW — deployment contract tests are intentionally limited to static file content. Logic-level testing of shell scripts is out of scope.
- **Recommendation:** Consider adding a test that asserts `backend/.env.example` and `deploy/split-backend.env.example` both contain the full set of `Backend Settings` fields (config.py) as a regression guard.

## Summary

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | `web.env` vs `payment.env` runbook conflict | HIGH | **RESOLVED** — owner decision: `web.env` for Web/API, `payment.env` for Payment Bot; scripts updated |
| 2 | `split-backend.env.example` API-only scope not explicit | LOW | **RESOLVED** — header comment + `PUBLIC_COMMERCE_SPLIT.md` updated |
| 3 | Ambiguous `location = /` in API nginx config | LOW | **CLARIFIED** — comment added |
| 4 | PM2 workers not defined | NONE | Correctly documented |
| 5 | Missing vars in production template | LOW | **RESOLVED** — `MONITOR_BOT_NOTIFY_ENABLED` added; templates split |
| 6 | No env-field-mapping or nginx-semantics tests | LOW | Test coverage gap (optional) |

**Overall:** The deployment configuration is preparation-only and structurally sound. The `web.env` vs `payment.env` conflict (finding #1) is resolved per owner decision: `shared/web.env` for Web/API runtime and `shared/payment.env` for Payment Bot runtime. Deploy scripts (`deploy-production.sh`, `preflight-production.sh`, `production-common.sh`) updated to load and validate each env file separately. PM2 processes are reloaded in isolated subshells so secrets do not leak across service boundaries. No production system was inspected.

## Post-audit changes (DEPLOY-001)

| File | Change |
|---|---|
| `deploy/production-web.env.example` | **NEW** — Web/API production env template (split from `production.env.example`) |
| `deploy/production-payment.env.example` | **NEW** — Payment Bot production env template |
| `deploy/production.env.example` | **REMOVED** — superseded by the two split templates |
| `deploy/scripts/production-common.sh` | Added `WEB_ENV`/`PAYMENT_ENV`, `load_web_environment()`/`load_payment_environment()`, `validate_web_environment()`/`validate_payment_environment()`; backward-compatible `load_production_environment()`/`validate_production_environment()` retained |
| `deploy/scripts/preflight-production.sh` | Calls `load_web_environment` + `validate_web_environment` + `load_payment_environment` + `validate_payment_environment` |
| `deploy/scripts/deploy-production.sh` | Bot steps source `PAYMENT_ENV`; Alembic steps source `WEB_ENV`; PM2 reload split into isolated subshells per service group |
| `docs/architecture/DEPLOYMENT.md` | Conflict warning replaced with separation statement; production contract updated |
| `docs/architecture/PUBLIC_COMMERCE_SPLIT.md` | Env template scope note added |
| `docs/workspace/INFRASTRUCTURE_CURRENT.md` | Deployment boundary updated to reflect env file separation |
