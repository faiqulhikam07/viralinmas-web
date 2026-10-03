# Customer Telegram Login Adapter V1

**Status:** V1 RUNTIME IMPLEMENTED / LOCAL-TESTED / PRODUCTION OPERATIONAL
**Scope:** browser-to-Web-to-Telegram proof transport for customer login
**Trust model:** Web owns customer identity and session; Telegram runtime only
supplies proof derived from an authoritative Telegram update.

## Boundary and ownership

```text
Browser
  -> Web: create login request
  -> Telegram: open canonical bot deep-link with opaque challenge
  -> Dedicated platform/login runtime: receive /start update
  -> Web trusted endpoint: signed proof (server-to-server)
  -> Web: status is PENDING/VERIFIED/EXPIRED/CONSUMED
  -> Browser: exchange challenge for HttpOnly CustomerSession
```

- **Web platform** owns `Customer`, `CustomerSession`, challenge lifecycle,
  account-active policy, and the customer auth contract.
- **Dedicated platform/login Telegram runtime** owns Telegram update handling
  and extracts the authoritative `telegram_user_id` plus username snapshot.
- The runtime must not access the Web database directly, create sessions, or
  decide customer authorization.
- Payment Bot remains a separate domain runtime. Shared PostgreSQL, if used,
  does not replace service authentication or an explicit contract.

## Current implementation boundary

The existing Web contract is:

1. `POST /api/v1/customer/auth/telegram/request` creates a random opaque
   challenge, stores only its SHA-256 hash, and returns the challenge,
   `start_parameter`, and expiry.
2. `verify_customer_telegram_login_request(...)` binds a pending request to a
   positive Telegram user ID and username snapshot, with row locking,
   expiry checks, and same-user retry behavior.
3. `POST /api/v1/customer/auth/telegram/exchange` resolves/creates the
   customer, creates the session, and consumes the request atomically.

The V1 authenticated transport, callback client, signature verifier, bot
identity assertion, and status endpoint are implemented and local-tested.
According to owner-provided production state on 2026-09-24, the dedicated
`viralinmas-login-bot` runtime is operational through
`scripts/run_customer_login_bot.py`; the frontend obtains its public handle
from `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME`. Token, proof key, handle value,
and other deployed environment values remain outside this repository.

## V1 contract

### Internal endpoint concept

`POST /api/v1/internal/customer-auth/telegram/proofs`

Web and the dedicated platform/login bot runtime implement this endpoint
contract locally and in the current production topology. It requires
HMAC-SHA256 headers, configured key/bot
identity, bounded timestamp skew, and a durable hashed event replay record. It
does not create a CustomerSession. Production credentials are provisioned only
in restricted runtime storage and are not documented or read by this task.

The browser-safe redacted status endpoint is:

`GET /api/v1/customer/auth/telegram/status?challenge=...`

It returns only status and expiry with `Cache-Control: no-store`.
It must be private service-to-service traffic over HTTPS and must not be
reachable successfully by a browser.

Minimal body:

```json
{
  "challenge": "<opaque challenge>",
  "telegram_user_id": 123456789,
  "telegram_username": "snapshot-or-null",
  "bot_key": "platform-login",
  "event_id": "<unique Telegram-update-derived id>",
  "issued_at": "2026-09-21T08:00:00Z"
}
```

`telegram_user_id` is authoritative; username is a mutable snapshot only.
Do not send token hashes, customer IDs, sessions, or unrelated Telegram
profile/payment data.

### Authentication and replay defense

- Prefer a per-bot integration credential held only by the runtime and Web,
  represented by a `key_id` and rotated without exposing the secret to the
  browser.
- Authenticate the request with HMAC over a canonical method, path, body
  digest, `key_id`, `issued_at`, and `nonce`/`event_id`.
- Require HTTPS, reject missing/unknown key IDs, reject timestamps outside a
  small skew window, and atomically record or otherwise reject a reused
  `event_id`/nonce.
- Use constant-time signature comparison and fail closed when credentials are
  absent, invalid, expired, or ambiguously configured.
- A static bearer secret is simpler but weaker: it cannot bind the body,
  timestamp, or unique event and makes retry/replay analysis less precise.
- The existing `X-Heartbeat-Secret` pattern is useful as a fail-closed
  operational precedent, but is insufficient by itself for a login proof
  unless upgraded to signed, replay-protected requests.

### Identity, idempotency, and errors

- Web verifies `bot_key` against the configured platform-login bot identity;
  the runtime must not self-assert an arbitrary bot identity.
- A first valid proof changes `PENDING` to `VERIFIED`.
- A repeated identical proof for the same challenge/user is idempotent and
  returns success without changing the identity.
- A different Telegram user for an already verified challenge returns a
  conflict; no overwrite is allowed.
- Unknown challenge: `404` or an indistinguishable not-found response.
- Expired challenge: `410`.
- Invalid signature, timestamp, nonce, bot identity, or schema: `401`/`403`
  as appropriate, with no identity details.
- Already consumed: conflict; never create another session through proof.
- Retries after an accepted response must be safe through `event_id` and
  challenge binding. The runtime should retry only boundedly and record the
  resulting response class.

### Rate limits and observability

- Rate-limit by bot credential, source/network identity, challenge hash, and
  bounded global budget. Do not use raw challenge values in logs.
- Audit accepted/rejected proof metadata: event ID, bot key, result class,
  timestamp, request correlation ID, and latency.
- Redact challenge, HMAC, Authorization headers, cookies, user IDs, and
  username where operationally possible. Never log raw request bodies or
  secrets by default.
- Alert on signature failures, replay spikes, cross-user conflicts, and
  expired-request abuse without turning logs into an identity oracle.

**Implemented budgets (AUTH-011).** All four unauthenticated entry points are
DB-backed and fail closed with one generic `429` that carries no existence or
identity signal. The charge happens before any challenge, proof, customer, or
session lookup:

| Surface | Per source identity | Per challenge / credential | Global |
|---|---|---|---|
| `POST /customer/auth/telegram/request` | 10 | — | 600 |
| `GET /customer/auth/telegram/status` | 1200 | 240 per challenge | — |
| `POST /customer/auth/telegram/exchange` | 10 | 5 per challenge | — |
| `POST /internal/customer-auth/telegram/proofs` | 120 | 600 per `key_id` | — |

The window (default 10 minutes) and each limit are bounded settings, so an
operator can widen or tighten them without a code change. Budgets reuse the
existing `admin_login_attempts` counter and its PostgreSQL advisory-lock
serialization under a dedicated `ctlg:` identifier namespace, so customer
login traffic never consumes or resets ADMIN login throttle counters. Every
identifier component is hashed before storage: no raw challenge, IP, or
credential key id is written to the throttle table, and nothing here logs or
returns those values.

The per-challenge status budget is derived from the browser UX contract, which
polls at most 80 times for one challenge, so 240 leaves headroom without
allowing an unbounded enumeration loop.

## Browser UX contract

V1 should:

1. Call the existing request endpoint.
2. Construct a deep-link only when a canonical, non-empty configured public
   bot username exists. Never invent a username or use a secret/token as URL
   configuration.
3. Open Telegram with the opaque `start_parameter`.
4. Poll a public status endpoint at a conservative interval while the request
   is pending.
5. On `VERIFIED`, call the existing exchange endpoint once, then enter `/app`.
6. Stop on `EXPIRED`, `CONSUMED`, timeout, tab cancellation, or terminal
   exchange error.

An explicit “Saya sudah verifikasi” action may be offered as a fallback, but
it should trigger one status check rather than bypassing the status contract.
Repeated exchange polling is not the V1 default because it creates noisy
conflicts and does not distinguish pending from invalid/consumed safely.

## Public status endpoint

A redacted endpoint is recommended:

`GET /api/v1/customer/auth/telegram/status?challenge=<opaque-challenge>`

Response data must be exactly one state plus safe expiry metadata, for example:

```json
{"status":"PENDING","expires_at":"2026-09-21T08:05:00Z"}
```

Allowed statuses: `PENDING`, `VERIFIED`, `EXPIRED`, `CONSUMED`.

It must never expose `telegram_user_id`, username, token hash, customer ID,
session data, or whether a particular identity was verified. To reduce
enumeration, use an opaque high-entropy challenge, short TTL, no-store
headers, rate limits, and uniform response shape/timing where practical.
The exchange remains the only operation that sets the customer cookie.

## Configuration

Non-secret runtime configuration:

- canonical public auth-bot username/handle;
- optional deep-link base/template;
- request TTL and polling/backoff limits;
- configured platform-login `bot_key` and key ID.

Secret runtime configuration:

- per-bot HMAC signing credential (or an approved equivalent);
- Telegram bot token held only by the Telegram runtime.

Secrets belong in environment/runtime secret storage, never in source,
frontend bundles, query strings, documentation examples, or logs.

## Threat controls

| Threat | Required control |
|---|---|
| Stolen challenge | Short TTL, high entropy, HTTPS, no identity disclosure; possession alone is not proof without Telegram update + trusted callback. |
| Challenge replay | Single-use state, expiry, row locking, consumed terminal state, event/nonce replay store. |
| Forged Telegram user ID | Web accepts it only from an authenticated, configured bot runtime; browser cannot supply trusted proof credentials. |
| Forged bot callback | HMAC/signature, key ID, timestamp, nonce/event ID, HTTPS, fail-closed verification. |
| Browser calling trusted endpoint | Separate internal auth and network policy; no CORS/browser credential path; browser gets only public status/exchange. |
| Expired challenge | Enforce expiry at proof and exchange; return terminal `EXPIRED`. |
| Duplicate Telegram update | Event idempotency plus same-challenge/same-user idempotency. |
| Two users on one challenge | First valid binding wins; later different user gets conflict. |
| Retry ambiguity | Bounded retries, event ID, idempotent proof handling, correlation IDs. |
| Log leakage | Redaction and no raw challenge/signature/body logging. |
| Username mutability | `telegram_user_id` is authority; username is replaceable snapshot only. |
| Inactive account | Web rejects at exchange according to current inactive-account policy. |
| CSRF | Exchange is browser state-changing: retain same-site HttpOnly cookie policy, validate allowed origin/CSRF policy used by Web, and never accept trusted proof from browser. |
| Rate abuse | Per-challenge, per-IP/client, bot credential, and global limits; bounded request creation and status polling. |

## Option comparison

| Option | Coupling | Security | Operations | Reuse | Future fit | Migration impact |
|---|---|---|---|---|---|---|
| **A. Dedicated platform/login bot** | Low domain coupling; explicit platform adapter | Strongest separation and least privilege | One more runtime, credential, monitoring, and deploy surface | Reusable for future platform auth | Best for multiple products/bots and stable Web authority | Add adapter contract without changing Payment Bot |
| **B. Reuse Payment Bot** | High: payment handlers, one-token runtime, local state, and domain policy become auth-coupled | Larger blast radius; current repo has no signed callback or external proof contract | Fewer processes initially, but harder incident/release isolation | Reuses Telegram update handling only, not a safe auth contract | Poor as platform identity authority | Requires extracting callback/auth concerns and separating payment behavior |
| **C. Login Widget / Mini App style** | Potentially lower bot callback code, but depends on Telegram-compatible deployment and exact verification model | Safe only if Telegram payload/signature and origin/session binding are verified correctly | External UI/platform constraints; Mini App adds frontend/runtime surface | Reuses Telegram client UX, not current internal verifier directly | Viable alternative if compatibility and product UX are confirmed | Replaces or supplements deep-link adapter; requires contract review, not a shortcut |

**Conclusion:** A is the implemented V1 choice. C remains a future
compatibility spike, not an assumed implementation. B is not the platform auth
boundary.

## Remaining operational decisions / verification

- Evaluate HMAC versus a stronger asymmetric/mTLS deployment contract.
- Review status polling interval, TTL, and network/private-ingress policy.
- Confirm whether inactive customers remain blocked at exchange (current code
  blocks them).
- Confirm operational owner, rotation procedure, and incident response for the
  per-bot credential.
- Size the new budgets above against real production login volume before
  rollout; they are bounded settings, not a measured capacity plan.

The dedicated-bot choice is already implemented and operational. The items
above are future hardening/operations questions and do not authorize credential
inspection or runtime mutation.
