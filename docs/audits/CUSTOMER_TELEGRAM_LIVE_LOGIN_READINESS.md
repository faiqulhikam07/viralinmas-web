# Telegram Customer Live Login Readiness Audit

**Repository:** `viralinmas-web`
**Scope:** readiness audit and architecture design only
**Checkpoint:** `main @ c0e09df` — `feat(web): add customer portal shell`
**Runtime implementation:** NONE
**Secrets read:** NO
**Production/live Telegram:** NONE

## Verdict

**PASS** for the existing browser challenge and exchange foundation, but
**BLOCKED** for live login until a trusted Telegram runtime transport and
owner-approved bot/credential configuration exist.

The task is not blocked by the customer session model. It is blocked by the
missing live adapter between a Telegram update and
`verify_customer_telegram_login_request(...)`.

## Facts: current flow

- **Browser request:** `POST /api/v1/customer/auth/telegram/request`.
- **Challenge storage:** `customer_telegram_login_requests` stores a SHA-256
  challenge hash, `PENDING`/`VERIFIED`/`CONSUMED`, expiry, verified Telegram
  user ID, username snapshot, and timestamps. The current TTL configuration is
  5 minutes by default and bounded to 1–60 minutes.
- **Trusted verification:** `verify_customer_telegram_login_request(...)`
  already validates positive Telegram ID, locks the row, enforces expiry,
  binds the first user, permits an identical-user retry, and rejects a
  different user.
- **Browser exchange:** `POST /api/v1/customer/auth/telegram/exchange`
  exchanges only `VERIFIED` requests, resolves/creates the customer, creates
  the customer session, and consumes the request atomically. It sets the
  HttpOnly customer cookie with `SameSite=Lax`.
- **Frontend:** the customer `/app` currently renders an auth-required state
  on `401`; no live-login UI/deep-link/status polling exists.
- **Missing live step:** Telegram receives `/start <challenge>`, extracts
  authoritative Telegram identity, and sends an authenticated proof to Web.
  No such runtime, endpoint, callback client, bot identity binding, or public
  status endpoint exists today.

## Bot options

### A. Dedicated platform/login bot

- **Coupling:** low; isolates customer identity from payment business logic.
- **Security:** narrow credential and least-privilege proof path; smaller
  compromise blast radius.
- **Operational complexity:** one extra runtime, deployment, monitoring, and
  credential rotation process.
- **Reuse:** reusable adapter for future platform customer products.
- **Future fit:** best match for Web-owned identity/session authority and
  multiple future bots.
- **Migration impact:** add a new explicit contract; no Payment Bot changes.

### B. Reuse Payment Bot

- **Coupling:** high; current runtime is a single polling Payment Bot with
  payment/admin handlers, local conversation state, and one implicit bot
  identity.
- **Security:** payment-token compromise and login-proof compromise would
  share a larger blast radius. The repo has no generic signed callback or
  replay protocol.
- **Operational complexity:** fewer processes initially, but releases,
  incidents, authorization, and state become harder to isolate.
- **Reuse:** Telegram update handling and observed user IDs are reusable
  concepts, not a reusable trusted login interface.
- **Future fit:** poor platform identity boundary.
- **Migration impact:** would require extracting and hardening a cross-service
  auth adapter before it could be trusted.

### C. Telegram Login Widget / Mini App style

- **Coupling:** can reduce custom bot callback code, but introduces Telegram
  widget/Mini App compatibility, origin, payload-signature, and UX
  constraints.
- **Security:** acceptable only with Telegram’s signed payload verification,
  freshness, audience/origin binding, and Web session binding; not automatic.
- **Operational complexity:** potentially less bot runtime code, but more
  Telegram-client/platform and frontend integration constraints.
- **Reuse:** reuses Telegram client UX, not the existing internal verifier as-is.
- **Future fit:** worth a compatibility spike if product UX requires it.
- **Migration impact:** could replace the deep-link adapter, but requires a
  separate contract/security review.

**Comparison conclusion:** recommend A for V1. Do not select B for speed.
Treat C as a future compatibility investigation, not an assumed drop-in.

## Recommended V1

- **Runtime:** a dedicated platform/login Telegram runtime receives
  `/start <challenge>` and sends proof to Web. It must not access the Web
  database or create sessions.
- **Flow:** browser creates request -> opens a deep-link only with a canonical
  configured public bot username -> runtime validates Telegram update and
  signs proof -> Web verifies signature/identity/replay/expiry and calls the
  existing service -> browser observes redacted status -> browser exchanges
  once -> `/app`.
- **Browser UX:** status polling is the safest minimal V1. An explicit
  “Saya sudah verifikasi” button may trigger a status check, but repeated
  exchange polling should not be the default.
- **Ownership boundary:** Web owns customer identity, account-active policy,
  challenge state, session, and exchange; the dedicated runtime supplies only
  Telegram proof from its update. Payment Bot remains its own domain.

## Bot -> Web trust contract

- **Endpoint concept:** future internal
  `POST /api/v1/internal/customer-auth/telegram/proofs`. This is not
  implemented in this batch.
- **Authentication:** HTTPS plus per-bot HMAC credential, `key_id`, canonical
  request signing, constant-time verification, and fail-closed missing/invalid
  configuration. An asymmetric or mTLS variant remains an owner decision.
- **Replay defense:** short `issued_at` skew window, unique `event_id`/nonce
  recorded atomically, challenge TTL, row locking, and terminal
  `CONSUMED`.
- **Bot identity:** configured stable `bot_key` mapped to the canonical
  platform/login bot; never trust an arbitrary body field without auth.
- **Browser bypass prevented:** trusted endpoint has no browser auth/CORS path;
  browser has only request, redacted status, and exchange surfaces.
- **Retry/idempotency:** same event/challenge/user is idempotent; a different
  user conflicts; bounded retry and correlation IDs handle ambiguous delivery.

## Status/polling

- **Needed:** yes, to let the browser distinguish pending proof from a
  terminal exchange result without exposing identity.
- **Proposed contract:** `GET
  /api/v1/customer/auth/telegram/status?challenge=...` returns only
  `PENDING`, `VERIFIED`, `EXPIRED`, or `CONSUMED`, plus safe `expires_at`
  metadata.
- **Sensitive data exposed:** none. Never return Telegram user ID, username,
  token hash, customer ID, session data, or proof details.
- **Enumeration/replay controls:** high-entropy opaque challenge, short TTL,
  `Cache-Control: no-store`, rate limiting, uniform shape, and no identity
  disclosure. Exchange remains the only cookie-setting operation.

## Configuration

- **Non-secret:** canonical auth bot username/public handle, optional
  deep-link base/template, login bot key/ID, request TTL, polling/backoff
  limits.
- **Secret:** per-bot Web-signing credential and Telegram bot token.
- **Storage:** environment/runtime secret manager only; never query strings,
  browser bundles, repository, docs examples, or logs.

## Security assessment

- **Stolen challenge:** possession is insufficient without Telegram proof;
  short TTL and no-store/rate limits reduce impact.
- **Forged Telegram identity:** Web accepts identity only from authenticated
  configured runtime; `telegram_user_id` is authoritative.
- **Forged callback:** HMAC/signature, key ID, HTTPS, timestamp, nonce/event
  replay protection, and fail-closed verification.
- **Duplicate update:** idempotent event handling and terminal request state.
- **Expired request:** proof and exchange enforce expiry and return terminal
  `EXPIRED`/`410` semantics.
- **Cross-user challenge:** first valid binding wins; another user gets
  conflict and cannot overwrite.
- **Logging:** redact challenge, signatures, headers, cookies, IDs, username,
  and raw body; audit result class and correlation ID instead.
- **Rate abuse:** limit request creation, status reads, proof attempts, and
  per-bot/global traffic.
- **Username mutability:** username is only a snapshot; identity is numeric
  Telegram user ID.
- **Inactive account:** current exchange rejects inactive customers with `403`.
- **CSRF:** preserve Web’s SameSite/CSRF/origin policy for state-changing
  exchange; trusted proof is never accepted from a browser.
- **Bot/Web retry ambiguity:** event IDs, bounded retries, idempotent proof
  semantics, and observability are required.

## Payment Bot

- **Inspected read-only:** YES, only relevant runtime/docs; no secrets,
  `.env`, token, database, or virtual-environment data inspected.
- **Reusable:** Telegram update/user observation concepts only. No generic
  callback transport, HMAC/signature, heartbeat secret, or platform identity
  interface was found.
- **Coupling concerns:** polling single-bot runtime, payment/admin handlers,
  implicit token-derived identity, local conversation persistence, and
  domain/database coupling make it unsuitable as the platform auth boundary.
- **Source modified:** NO.

## Migration

NONE.

## Runtime source changes

NONE.

## Owner decisions

- Dedicated login-bot ownership and canonical username.
- HMAC versus asymmetric/mTLS transport.
- Internal endpoint ingress/network policy and polling parameters.
- Credential rotation/incident owner.
- Confirmation that current inactive-customer exchange behavior remains policy.

This audit does not self-lock any architecture decision in `DECISIONS.md`.

## Required report

| Item | Result |
|---|---|
| MASTER_CHECKLIST | UNCHANGED |
| CURRENT_TASK | UPDATED |
| WEB CHAT CONTEXT | UPDATED |
| DECISIONS | UNCHANGED |
| Secrets read | NO |
| Production/live | NONE |
| Git mutation | NONE |
| Runtime implementation | NONE |
