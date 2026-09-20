# Customer Portal Readiness Audit

**Tanggal:** 2026-09-21
**Repository:** `viralinmas-web`
**Branch:** `audit/customer-portal-readiness`
**Base:** `main @ 53ef717`
**Scope:** audit readiness saja; tidak ada implementasi portal, auth, gateway,
migration, atau perubahan runtime.

## 1. Executive summary

**Verdict: PASS untuk deliverable audit; Customer Portal belum siap dibangun
sebagai fitur lengkap.**

Web sudah memiliki fondasi public website, katalog produk, customer identity
commerce, commerce order, dan payment abstraction. Fondasi tersebut masih
berada pada sisi admin/internal dan belum menjadi pengalaman customer-owned.

Minimum viable Customer Portal (V1) yang layak adalah portal generic untuk
identitas Telegram, profil, daftar order, status payment terverifikasi, dan
support reference. V1 tidak boleh menjanjikan rental provisioning, source
download, subscription renewal, atau plan baru sebelum domain produknya final.

Temuan utama:

- `customers` terpisah dari Payment Bot `users` dan memiliki unique
  `telegram_user_id`.
- `commerce_orders` dan `commerce_payments` sudah terpisah dari transaction VIP.
- Semua API customer/commerce yang ada masih memakai admin auth; tidak ada
  customer auth, customer-owned API, atau ownership filtering.
- Payment gateway nyata, webhook, `PAID` finalization, purchase, entitlement,
  subscription, dan checkout publik belum tersedia.
- Frontend yang ada adalah public catalog dan admin control plane; belum ada
  customer portal.

## 2. Existing backend foundation

| Domain | Status | Evidence and boundary |
|---|---|---|
| Customer | **EXISTS** | Model `Customer`, migration `1ba8446c8519`, read service, admin list/detail API. Telegram-native; email hanya optional snapshot. |
| Telegram identity/linking | **PARTIAL** | `telegram_user_id` authoritative dan unique; lookup by Telegram ID ada. Tidak ada Telegram login request, proof-of-control, linking flow, atau customer session. |
| Customer profile | **PARTIAL** | Field identity/email tersedia dan dapat dibaca admin; tidak ada customer profile API, update policy, atau self-service profile. |
| Product/catalog | **EXISTS** | `Product`, `ProductPlan`, `Capability`, `PlanCapability`, `ProductOffer`; public read API dan admin lifecycle tersedia. |
| Order | **EXISTS** | `CommerceOrder`/`CommerceOrderItem`; quote snapshot immutable, integer IDR, idempotent `request_id`, state awal `DRAFT` → `AWAITING_PAYMENT`/`CANCELLED`. API saat ini admin/owner. |
| Commerce payment | **PARTIAL** | `CommercePayment` dan provider-neutral Protocol/DTO/registry ada; hanya prepare/attach menuju `INITIATED`/`PENDING`. Tidak ada verified `PAID` path. |
| Subscription | **MISSING (commerce)** | Tidak ada model/service/API subscription commerce. Payment Bot membership/entitlement bukan subscription commerce customer. |
| Purchase | **MISSING** | Tidak ada purchase record atau source-delivery lifecycle. |
| Entitlement/access | **MISSING (commerce)** | `VipEntitlement` adalah domain Payment Bot; tidak boleh dipakai sebagai entitlement produk commerce. |
| Support/customer ticket | **PARTIAL, wrong domain for portal** | `PaymentSupportTicket` dan payment support API/UI tersedia untuk Payment Bot operations. Tidak ada customer commerce ticket API/ownership model. |

`bot_instances.customer_id` memberi future ownership link untuk rental, tetapi
provisioning/runtime rental tetap di luar readiness V1 dan status rental masih
PLANNING.

## 3. Existing frontend foundation

### Public

| Surface | Status | Finding |
|---|---|---|
| `/` | **EXISTS** | Public landing page. |
| `/products` | **EXISTS** | Public catalog dari product catalog API. |
| `/products/[slug]` | **EXISTS** | Product → Plan → Offer presentation; rental/source dijelaskan sebagai opsi, bukan plan baru. |
| Pricing | **PARTIAL** | Plan/offer presentation ada, tetapi catalog model tidak memiliki harga final; tidak ada pricing contract yang boleh dianggap checkout quote. |
| `/checkout` | **MISSING** | Product detail hanya membuat pre-filled Telegram order message; tidak ada checkout publik. |
| `/login` | **EXISTS, admin-only** | Login bertuliskan “Owner Control Panel”; redirect ke `/admin`, bukan customer login. |

### Customer

| Surface | Status |
|---|---|
| Portal/dashboard | **MISSING** |
| Orders | **MISSING** (admin order pages bukan customer portal) |
| Payments | **MISSING** (admin read-only commerce payment pages bukan customer portal) |
| Purchases/downloads | **MISSING** |
| Subscriptions | **MISSING** |
| Support | **MISSING** (admin Payment Support bukan customer support) |
| Account/profile | **MISSING** |

### Admin boundary

`/admin/customers`, `/admin/orders`, `/admin/payments`, `/admin/products`,
`/admin/plans`, dan halaman `/admin/payment/*` adalah internal management
surfaces. Mereka tidak boleh dihitung sebagai customer portal. `/admin/payment`
khususnya mengelola Payment Bot domain, meskipun ada beberapa halaman commerce
admin yang berdekatan.

## 4. Customer auth readiness

- **Customer login:** MISSING. Satu-satunya login adalah username/password
  admin pada `/api/v1/auth/login`.
- **Telegram connect/login:** MISSING. Tidak ada short-lived/single-use login
  request, Telegram proof verification, atau callback/handshake.
- **Session/token customer:** MISSING. `AdminSession` + HttpOnly cookie
  `viralinmas_session` hanya untuk admin.
- **Admin/customer separation:** PARTIAL/POSITIVE boundary. API yang ada
  menggunakan `get_current_admin`/`require_admin_or_owner`; belum ada customer
  principal sehingga portal belum dapat berjalan.
- **Account-linking safety:** PARTIAL foundation only. Unique
  `customers.telegram_user_id` mencegah duplikasi database, tetapi tidak
  membuktikan control atas akun Telegram dan tidak menyediakan unlink/relink
  policy.
- **Replay/impersonation:** UNIMPLEMENTED surface. Karena login/linking belum
  ada, belum ada nonce, expiry, single-use consumption, signature/proof, atau
  replay defense yang dapat diaudit.
- **Logout/session expiry:** ADMIN ONLY. Admin session memeriksa
  `expires_at`, revoked state, dan logout; mekanisme tersebut belum berlaku
  untuk customer.

Jangan menganggap `telegram_user_id` yang diketahui client sebagai credential.

## 5. Commerce domain readiness

Commerce platform sudah memiliki boundary yang benar:

- `Customer` berbeda dari Payment Bot `users`.
- `CommerceOrder`/`CommerceOrderItem` berbeda dari Payment Bot
  `transactions`/`transaction_items`.
- `CommercePayment` hanya ber-FK ke `CommerceOrder`.
- Katalog memakai hierarchy `Product → ProductPlan → ProductOffer`, dengan
  `Capability` sebagai feature registry.

Order saat ini adalah admin/owner-created quote. Amount dan currency disalin
server-side, item menyimpan snapshot, dan idempotency `request_id` sudah diuji.
Namun belum ada customer create/submit flow, payment confirmation, purchase,
delivery/license entitlement, atau subscription lifecycle.

Payment Bot domain tetap terpisah: `PaymentUser`, VIP packages, transactions,
VIP entitlements, membership, personal links, dan payment support adalah
otoritas transaksi/member Payment Bot. Data tersebut tidak boleh dipetakan
menjadi order/purchase/subscription customer tanpa contract eksplisit.

## 6. Payment gateway readiness

**Status: PARTIAL abstraction; production integration MISSING.**

- Ada `PaymentProvider` Protocol, neutral request/result DTO, registry, dan
  service boundary.
- `CommercePayment` canonical statuses sudah didefinisikan:
  `INITIATED`, `PENDING`, `PAID`, `FAILED`, `CANCELLED`, `EXPIRED`.
- P05 hanya membuat `INITIATED` atau optional provider attach ke `PENDING`.
- Tidak ada provider-specific adapter, credential usage, webhook receiver,
  signature verification, webhook idempotency, reconciliation, atau verified
  transition ke `PAID`.
- Tidak ada public checkout endpoint. Test memakai fake provider offline; itu
  bukan gateway production.
- Relasi order/payment sudah ada melalui `commerce_payments.order_id`, dengan
  unique `request_id` dan satu active payment per order.

Tidak ada provider yang dipilih atau dipanggil dalam audit ini.

## 7. Security/ownership findings

| Area | Finding | Risk/readiness |
|---|---|---|
| Customer ownership | Tidak ada customer principal atau endpoint yang memfilter resource berdasarkan authenticated customer. | **BLOCKER** untuk portal; customer belum dapat membaca resource miliknya secara aman. |
| Admin/customer API boundary | Customer, order, dan payment routes menggunakan admin dependencies. | Saat ini boundary internal konsisten; jangan expose routes ini sebagai customer API. |
| IDOR | Admin order endpoint menerima `customer_id`/`order_id` dan mengambil record langsung. Ini admin-authorized behavior, bukan customer isolation. Jika dipakai customer tanpa owner predicate, menjadi IDOR. | **Design gate** sebelum portal API. |
| Telegram identity | Unique DB ID bagus untuk deduplication, tetapi bukan proof-of-control. | **BLOCKER** auth/linking. |
| Secrets | Audit tidak membaca `.env` aktual/secret. Source provider abstraction menyatakan tidak ada credential/provider production di P05. | Tidak ada raw secret exposure yang ditemukan pada surface yang diaudit. |
| Payment trust boundary | `PAID` belum dapat dicapai dari HTTP/admin P05; webhook/signature boundary belum ada. | Aman untuk current scope; gateway integration wajib menambah verification/idempotency. |
| Audit/events | Order/payment admin actions menulis `AuditLog`; customer auth, linking, ownership reads, dan payment webhook event model belum ada. | Required for portal/payment readiness. |

## 8. Automated test coverage

### Existing automated coverage

- `test_customer_core.py`: customer identity/read foundation.
- `test_commerce_order_api.py`: order creation, validation, state transitions,
  snapshots, and idempotency/ownership-related service behavior.
- `test_commerce_payment_api.py` dan `test_commerce_payment_postgres.py`:
  provider-neutral prepare, active-payment constraint, replay/conflict,
  amount copying, and explicit absence of public status/capture/webhook
  routes.
- `test_product_catalog.py`, `test_public_product_catalog_api.py`, dan
  `test_public_product_catalog_list.py`: catalog hierarchy/public read.
- `test_public_offer_presentation.py`: public offer semantics.
- `test_cookie_security.py`, `test_csrf_protection.py`, dan auth rate-limit
  tests: admin auth security, bukan customer auth.
- Payment Bot membership/entitlement/support tests exist, tetapi menguji
  Payment Bot domain dan tidak membuktikan commerce portal behavior.

### Missing automated coverage

- Telegram login proof, single-use nonce, replay, expiry, linking/relink,
  and customer logout/session expiry.
- Customer API ownership isolation for profile, orders, payments, purchases,
  subscriptions, and support tickets.
- Negative IDOR tests using two customers and cross-resource IDs.
- Public checkout and customer order/payment history.
- Verified gateway webhook signature, webhook idempotency, reconciliation,
  and order/payment finalization.
- Commerce purchase, license/download entitlement, and subscription lifecycle.

Scripts under `backend/scripts/` are operational/manual helpers and are not
counted as automated portal test coverage.

## 9. Gap matrix

| Capability | Current | Classification | Gate |
|---|---|---|---|
| Telegram customer identity | Model + unique ID | PARTIAL | Proof-of-control login/linking |
| Customer session | None | MISSING | HttpOnly/SameSite customer session + expiry/revoke |
| Customer profile | Admin read only | PARTIAL | Self-owned read/update contract |
| Product catalog | Public + admin | EXISTS | Keep product readiness flags authoritative |
| Checkout | Telegram chat handoff | MISSING | Final order/payment UX and legal readiness |
| Order history | Admin only | PARTIAL | Customer-owned read API and tests |
| Payment history | Admin read-only | PARTIAL | Verified payment lifecycle + receipt contract |
| Gateway/webhook | Neutral abstraction only | MISSING | Provider adapter, signature, idempotency |
| Purchase/delivery | None | MISSING | Source product/license policy |
| Subscription | None for commerce | MISSING | Rental lifecycle and renewal policy |
| Entitlement/access | Payment Bot VIP only | PARTIAL/wrong domain | Commerce entitlement model |
| Support | Payment Bot admin support | PARTIAL/wrong domain | Customer support ownership/thread model |
| Customer frontend | None | MISSING | `/app` shell after auth contract |

## 10. MUST HAVE NOW

- Freeze and approve the customer identity contract: Telegram proof-of-control,
  short-lived/single-use request, replay defense, link/relink policy, and
  customer session expiry/logout.
- Add customer-specific API boundary and ownership predicates before exposing
  any order/payment/profile data.
- Define generic read-only portal V1 around profile, catalog links, orders,
  payment status/history, and support reference.
- Add two-customer negative tests for every customer-owned resource.
- Keep commerce models and Payment Bot models separate in names, foreign keys,
  services, and authorization.

## 11. WAIT FOR PRODUCT READINESS

- Final Media and Menfess product contracts.
- Rental product, isolation, provisioning, expiry, and renewal policy.
- Source sale licensing, sanitized artifact, delivery, download, and support
  policy.
- Final legal/privacy/terms gate before public commerce activation.
- Gateway/provider selection and operational webhook/reconciliation contract.

## 12. DO NOT BUILD YET

- Starter/Pro/Max plan assumptions for Rental, Media, Menfess, or source sale.
- Purchase/download/license entitlement implementation.
- Subscription/renewal/expiry behavior for rental.
- Customer-facing `PAID` or “successful payment” state without verified
  provider/webhook contract.
- Reuse of Payment Bot VIP users, transactions, memberships, or entitlements
  as commerce customer records.
- Customer portal pages that call admin endpoints.

## 13. Recommended next coding batch

Implement **Customer Identity V1 + ownership read boundary only**, after this
audit is approved:

1. Telegram login/link request contract with short-lived, single-use,
   replay-safe proof (offline/fake Telegram tests only).
2. Separate customer session model/cookie and logout/expiry behavior.
3. `GET /customer/me` and read-only customer-owned order/payment endpoints with
   database ownership predicates; no checkout, gateway, webhook, purchase,
   subscription, or download yet.
4. Automated two-customer isolation and auth negative tests.
5. Minimal `/app` authenticated shell only after API tests pass.

This batch must not alter Payment Bot behavior or product statuses.

## Audit report

### CUSTOMER PORTAL READINESS AUDIT REPORT

**VERDICT:** PASS (audit complete; portal feature readiness remains PLANNING)

**BACKEND FOUNDATION:**

- customer: EXISTS
- Telegram identity: PARTIAL
- order: EXISTS (admin/owner surface)
- commerce payment: PARTIAL
- subscription: MISSING
- purchase: MISSING
- support: PARTIAL, Payment Bot admin domain only

**CUSTOMER AUTH:**

- status: NOT READY
- existing mechanism: admin username/password + `AdminSession` HttpOnly cookie
- gaps: Telegram proof/login, customer session, linking safety, replay defense,
  customer logout/expiry

**FRONTEND:**

- public: EXISTS (`/`, `/products`, `/products/[slug]`, demo/docs/FAQ)
- login: EXISTS, ADMIN ONLY
- portal: MISSING
- orders: MISSING for customer; admin pages exist
- payments: MISSING for customer; admin read-only pages exist
- subscriptions: MISSING
- support: MISSING for customer; Payment Bot admin support exists

**COMMERCE BOUNDARY:**

- separated from Payment Bot domain: YES
- findings: customer/order/payment tables and services are separate; no
  customer-owned authorization or downstream purchase/subscription yet

**PAYMENT GATEWAY:**

- status: abstraction only
- existing integration: provider-neutral Protocol/DTO/registry and fake-test
  provider; no production provider
- gaps: adapter, credentials/config, webhook signature/idempotency,
  reconciliation, verified `PAID`

**SECURITY:**

- ownership isolation: absent for customer APIs because customer APIs absent
- IDOR: no customer IDOR surface found; direct-ID admin reads must not be reused
  for customer routes
- auth boundary: admin boundary exists; customer boundary missing
- findings: Telegram ID is not a login credential; customer ownership and
  audit events are required

**TEST COVERAGE:**

- existing: customer core, catalog/public pages, commerce order/payment,
  admin auth/cookie/CSRF, Payment Bot domain tests
- missing: customer auth/linking/session, customer ownership/IDOR, checkout,
  verified webhook, purchase, subscription

**MUST HAVE NOW:**

- Customer Identity V1, separate session, ownership-filtered read API, and
  two-customer negative tests.

**WAIT FOR PRODUCT READINESS:**

- Rental/Media/Menfess/source policies, licensing/delivery, legal gate, and
  provider/webhook contract.

**DO NOT BUILD YET:**

- Pricing/plan invention, rental/source lifecycle, purchase/download,
  subscription renewal, or Payment Bot domain reuse.

**RECOMMENDED NEXT CODING BATCH:**

- Customer Identity V1 + customer-owned read boundary, without checkout,
  gateway, webhook, purchase, subscription, or download.

**DOCS CHANGED:**

- `docs/audits/CUSTOMER_PORTAL_READINESS_AUDIT.md`
- `docs/CURRENT_TASK.md`

**MASTER CHECKLIST:** UNCHANGED
**SOURCE/RUNTIME CHANGES:** NONE
**SECRETS READ:** NO
**PRODUCTION/LIVE ACTION:** NONE
**GIT DIFF --CHECK:** pending validation
**GIT MUTATION:** NONE
**STOP — JANGAN COMMIT/PUSH**
