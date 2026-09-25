# VIRALINMAS MASTER DOKUMEN KEBUTUHAN PRODUK (PRD)

**Versi:** 3.0.1
**Status:** AKTIF — ARAH PRODUK UTAMA
**Tanggal berlaku:** 11 September 2026
**Cakupan:** Platform VIRALINMAS — operasi internal, produk bot, website publik, portal customer, commerce, rental bot, penjualan source code, monitoring, dan ekspansi bot di masa depan.

> Dokumen ini adalah acuan utama untuk **apa yang dibangun VIRALINMAS, mengapa dibangun, batas produk, arah arsitektur, roadmap, dan keputusan besar**. Status implementasi harian/batch dipantau di `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`.

---

## 0. Tata Kelola Dokumen

### 0.1 Hierarki sumber kebenaran

Jika ada konflik informasi, gunakan urutan berikut:

1. **Instruksi terbaru owner yang dinyatakan secara eksplisit.**
2. **Repo, branch, dan Git state aktual** pada repository terkait.
3. **Source code dan automated tests** untuk fakta implementasi.
4. **`docs/CURRENT_TASK.md` masing-masing repo** untuk current checkpoint.
5. **Master PRD, Master Checklist, Architecture, dan Decisions** untuk contract
   canonical sesuai fungsi dokumennya.
6. **Chat-context** untuk continuity ringkas.
7. Dokumen di `audits/`, `archive/`, handoff, dan report lama hanya sebagai
   **historical evidence**.

Satu batch coding yang selesai **tidak otomatis mengubah arah produk**. Perubahan terhadap arsitektur, scope, actor/role, model komersial, atau kebijakan keamanan wajib memperbarui PRD ini.

### 0.2 Workflow development saat ini

Workflow batch saat ini mengikuti proses berikut:

- OWNER berdiskusi dengan GPT Chat sebagai Technical Lead.
- GPT Chat menentukan batch/task dan acceptance criteria, lalu memberi prompt
  executor siap copy-paste.
- OWNER memilih executor/model sendiri.
- Executor inspect, implement, dan automated test, lalu memberi report tanpa
  Git mutation.
- GPT Chat review PASS/FIX/NEXT. Setelah PASS, GPT Chat memberi Git commands
  exact-path dalam satu blok; OWNER yang menjalankan Git.
- Lanjut hanya setelah keputusan owner. Jangan membuat task baru hanya untuk
  mengisi NEXT.
- Development tetap **local-first** dan tiap project memiliki Git history
  masing-masing.
- Push, merge, production, destructive action, live Telegram/payment, dan
  production database tetap owner-only.
- Google Drive dapat digunakan untuk menyimpan versi dokumen/artifact dan backup arsip yang aman.
- VPS/production **bukan** tempat development.
- Secret, `.env` production, bot token, Telegram session, private key, database production, dan recovery credential tidak boleh masuk PRD, Git, atau ZIP yang dibagikan.

### 0.3 Policy update dokumentasi

Update dokumentasi berdasarkan perubahan evidence, bukan sebagai kewajiban
blanket pada setiap batch:

- `docs/CURRENT_TASK.md`: bila active task, scope, evidence, atau status berubah.
- `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`: bila status implementasi portfolio
  berubah.
- Root `CHANGELOG.md`: hanya untuk milestone stable/merged.
- README project: hanya bila onboarding, project map, cara menjalankan, atau
  canonical links berubah.
- Architecture/PRD: hanya bila technical/product contract atau architecture
  berubah.
- Audit/report: hanya bila task memang audit/review atau evidence khusus perlu
  direkam.

---

# 1. Visi Produk

## 1.1 Visi utama

**VIRALINMAS akan berkembang menjadi platform otomasi Telegram dan operating system bisnis bot.**

VIRALINMAS bukan hanya kumpulan bot Telegram dan bukan hanya dashboard admin internal. Dalam jangka panjang platform memiliki tiga area pengguna dan satu platform core bersama:

1. **PUBLIC** — website publik/storefront untuk melihat produk, demo, pricing, rental bot, dan pembelian source code.
2. **CUSTOMER** — portal customer untuk order, payment, subscription, bot rental, purchase source, download/delivery, dan support.
3. **ADMIN / OWNER** — control plane internal untuk operasi bisnis, bot, customer, payment, audit, support, deployment, dan monitoring.
4. **PLATFORM CORE** — identity, commerce, bot registry/fleet, action queue, observability, support, audit, dan shared data services.

Bot Telegram tetap menjadi runtime mandiri jika itu lebih aman dan sederhana. Website berfungsi sebagai **control plane dan business platform**, bukan pengganti paksa seluruh runtime bot.

## 1.2 Tujuan bisnis

VIRALINMAS harus dapat mendukung model bisnis berikut tanpa menduplikasi definisi produk:

- Menjalankan bot internal VIRALINMAS.
- Menjual akses/jasa melalui Payment Bot saat ini.
- Menjual **lisensi source code** untuk bot tertentu.
- Menyewakan/hosting bot instance untuk customer dengan model subscription.
- Menampilkan produk dan demo secara publik tanpa login.
- Memberikan portal sederhana kepada customer setelah pembelian/rental.
- Memberikan owner/admin satu pusat kontrol untuk banyak bot.
- Menambahkan produk bot baru tanpa mendesain ulang seluruh web.
- Mendeteksi gangguan operasional melalui observability terpusat dan Monitor Bot.

## 1.3 Prinsip produk

- **Kebenaran payment dan akses lebih penting daripada polish UI.**
- UX harus sederhana untuk owner, admin, customer, dan visitor.
- Public website bersifat **guest-first**.
- Identitas customer sedapat mungkin **Telegram-native**.
- OWNER tetap menjadi root authority.
- ADMIN memakai prinsip least privilege dan semua aksi penting harus auditable.
- Gunakan stable ID dan state machine yang eksplisit.
- Aksi destruktif wajib memiliki guardrail.
- Hindari duplikasi business logic antara bot dan web bila bisa memakai domain contract bersama.
- Coding dilakukan dalam batch kecil dengan test, audit, commit, dan dokumentasi.
- Jangan menambah Redis/Celery, Kubernetes, microservices, atau multi-tenancy kompleks sebelum skala benar-benar membutuhkannya.

---

# 2. Area Produk VIRALINMAS

## 2.1 PUBLIC — website/storefront VIRALINMAS

Website publik bukan dashboard admin. Website publik merepresentasikan VIRALINMAS sebagai bisnis software/automation.

### Tujuan

- Menjelaskan produk dan layanan VIRALINMAS.
- Menampilkan katalog bot yang tersedia.
- Membandingkan plan/capability.
- Menampilkan demo, screenshot/video, dokumentasi, FAQ, dan informasi trust.
- Menawarkan **Sewa Bot** dan **Beli Source** sebagai mode pembelian.
- Visitor dapat melihat produk dan demo tanpa login.
- Login/identity baru diminta saat benar-benar diperlukan, misalnya checkout.

### Route publik yang direncanakan

| Route | Tujuan |
|---|---|
| `/` | Home / brand / highlight produk |
| `/products` | Katalog produk |
| `/products/payment-bot` | Detail Payment Bot |
| `/products/media-bot` | Detail Media Bot saat siap |
| `/products/menfess-bot` | Detail Menfess Bot saat siap |
| `/pricing` | Perbandingan plan dan offer |
| `/rent` | Penjelasan/offer rental |
| `/buy-source` | Penjelasan/offer beli source |
| `/demo/...` | Demo dummy/sandbox |
| `/docs` | Dokumentasi publik |
| `/faq` | FAQ |
| `/checkout/...` | Checkout |
| `/login` | Login/connect customer Telegram |

### Arah visual

- Modern, clean, premium, bergaya SaaS/software company.
- Informasi produk mudah dibandingkan.
- Demo harus jelas diberi label **Demo Mode** dan tidak boleh memakai data production.

## 2.2 CUSTOMER — portal customer

Portal customer melayani orang yang menyewa bot, membeli source code, atau keduanya.

### Identity customer

Target default adalah **Telegram-native/passwordless**:

- `telegram_user_id` menjadi identity stabil.
- Username Telegram hanya snapshot/profile yang dapat berubah.
- Browsing publik tidak membutuhkan login.
- Checkout dapat memulai verifikasi Telegram melalui deep-link/login request berumur pendek.
- Email dapat dikumpulkan opsional untuk receipt/support, tetapi registrasi customer tidak bergantung pada email/password kecuali owner mengubah kebijakan ini nanti.

### Area customer yang direncanakan

| Route | Tujuan |
|---|---|
| `/app` | Dashboard customer |
| `/app/bots` | Daftar bot rental |
| `/app/bots/{id}` | Detail/config/status BotInstance |
| `/app/purchases` | Purchase source |
| `/app/subscriptions` | Subscription rental |
| `/app/orders` | Order |
| `/app/payments` | Riwayat payment |
| `/app/downloads` | Download/delivery berlisensi |
| `/app/support` | Support |
| `/app/account` | Account yang terhubung ke Telegram |

### Batas keamanan customer

Customer tidak boleh mendapatkan:

- credential root/VPS
- credential database internal
- `.env` production mentah
- secret owner/admin
- bot token/config customer lain
- data customer lain
- internal source repository kecuali lisensi source tersebut memang memberikannya

## 2.3 ADMIN / OWNER — management control plane

Area admin adalah pusat operasi VIRALINMAS.

### OWNER

OWNER adalah otoritas tertinggi bisnis/sistem. OWNER dapat:

- mengelola admin dan permission
- menyetujui pembuatan admin
- mengelola produk, plan, pricing, dan offer
- mengoperasikan domain bot internal
- melihat metrik bisnis/keuangan
- menjalankan aksi berisiko tinggi yang sudah diberi guardrail
- mengakses audit dan monitoring
- mengelola release/deployment metadata
- mengelola system settings

### ADMIN

ADMIN adalah role delegasi. Dari baseline OWNER/ADMIN, permission nantinya berkembang menjadi capability-based, misalnya:

- payment operations
- customer support
- catalog management
- bot operations
- finance read-only
- deployment read-only
- monitoring
- admin management tetap owner-only secara default

### Informasi arsitektur admin yang direncanakan

| Route | Tujuan |
|---|---|
| `/admin` | Overview bisnis + fleet + sistem |
| `/admin/customers` | Customer management |
| `/admin/products` | Product management |
| `/admin/plans` | Plan/capability/offer |
| `/admin/orders` | Orders |
| `/admin/payments` | Commerce payments |
| `/admin/purchases` | Source purchases |
| `/admin/subscriptions` | Rental/subscription |
| `/admin/bot-instances` | Customer/internal BotInstance |
| `/admin/bots` | Bot registry/fleet |
| `/admin/payment/...` | Operasi Payment Bot |
| `/admin/media/...` | Operasi Media Bot saat terintegrasi |
| `/admin/menfess/...` | Operasi Menfess saat terintegrasi |
| `/admin/telegram-actions` | Telegram outbox/worker |
| `/admin/monitoring` | Health/alerts/incidents |
| `/admin/support` | Support |
| `/admin/admins` | Akun admin internal |
| `/admin/audit-logs` | Audit |
| `/admin/settings` | Platform settings |

Route existing dapat dimigrasikan bertahap. Tidak perlu melakukan mass rewrite route sebelum functional parity stabil.

---

# 3. Portofolio Bot

VIRALINMAS membedakan **bot produk/bisnis**, **bot operasi internal**, dan **bot instance milik customer**.

## 3.1 Payment Bot — flagship dan prioritas pertama

Status: **business logic Payment Bot terbaru dianggap final baseline untuk fase migrasi saat ini**.

Peran utama:

- penjualan package/VIP
- transaction lifecycle
- promo
- manual payment/claim
- entitlement/access
- membership/rejoin
- support
- broadcast
- channel
- talent/VCS
- owner operations yang secara bertahap dipindahkan ke Web

Prinsip migrasi:

- Payment Bot tetap melayani user Telegram.
- Website mengambil alih **management/control owner**, bukan menggantikan interface customer Telegram.
- PostgreSQL menjadi shared source-of-truth untuk domain yang sudah dimigrasikan.
- Web tidak boleh membuat versi business rule baru yang bertentangan dengan Payment Bot final.
- Aksi Telegram dari Web dilakukan melalui queue/outbox/worker yang audited.

## 3.2 Media Bot — produk berikutnya

Media Bot masuk roadmap resmi, tetapi integrasinya dilakukan **setelah** Payment Bot control plane dan operational foundation cukup stabil.

Scope awal yang akan diaudit sebelum coding:

- deep-link media
- statistik click/view bila tersedia
- force subscribe
- channel publik/private
- media/category CRUD
- staged upload
- auto-post
- caption/default caption
- broadcast
- auto-delete scheduler
- activity log
- channel settings
- akses customer/internal sesuai model bisnis

Sebelum integrasi, wajib dibuat **PRD khusus Media Bot** berdasarkan source aktual.

## 3.3 Menfess Bot — produk kandidat

Menfess masuk roadmap, tetapi **tidak boleh langsung dicoding hanya berdasarkan asumsi**.

PRD khusus Menfess minimal harus mendefinisikan:

- submission lifecycle
- moderation
- token/credit jika digunakan
- anti-spam/rate limiting
- privacy/anonymity policy
- delivery/channel behavior
- payment/top-up bila digunakan
- admin controls
- analytics
- abuse/report handling

## 3.4 Monitor Bot — bot internal operasi

Monitor Bot bukan produk customer pada V1. Ia menjadi interface owner/admin untuk observability.

Fungsi target V1:

- menerima alert critical/warning
- query status sistem
- melihat kesehatan bot/fleet
- melihat queue failure
- melihat backup terakhir
- melihat incident
- acknowledge alert/incident secara audited

Command contoh:

- `/status`
- `/bots`
- `/alerts`
- `/queues`
- `/backups`
- `/incidents`
- `/version`

Monitor Bot V1 **read-only + acknowledge**. Tidak menyediakan remote destructive control seperti drop database, delete instance, atau unrestricted shell.

## 3.5 BotInstance customer

Untuk model rental, customer tidak menjalankan source internal langsung. Rental menghasilkan **BotInstance** terkontrol.

V1 lebih mengutamakan isolasi per customer dibanding shared multi-tenancy kompleks.

---

# 4. Model Produk dan Commerce

## 4.1 Model komersial

Gunakan struktur:

`Product → Plan → Capability → Offer`

### Product

Produk logis, misalnya:

- Payment Bot
- Media Bot
- Menfess Bot

### Plan

Tier capability, contoh nama sementara:

- Basic
- Pro
- Ultimate / Full

Nama final belum dikunci.

### Capability

Feature stabil yang dapat dimiliki suatu plan, misalnya:

- broadcast
- promo
- support
- multi-channel
- analytics
- advanced monitoring

Capability memakai ID stabil agar UI, backend, dan entitlement tidak bergantung pada nama marketing.

### Offer

Cara customer memperoleh produk:

- `RENTAL`
- `SOURCE_PURCHASE`

Rental dan beli source **bukan Product terpisah**.

## 4.2 Rental lifecycle

Target lifecycle:

`Customer → Order → Payment → Subscription → BotInstance`

Subscription mengatur:

- start/expiry
- renewal
- cancellation
- grace period
- plan
- status

BotInstance mengatur:

- bot definition/release
- customer owner
- token/config secret
- runtime status
- version
- health
- allowed configuration

## 4.3 Source purchase lifecycle

Target lifecycle:

`Customer → Order → Payment → Purchase → License/Delivery Entitlement → Versioned Download`

Source artifact harus:

- sudah disanitasi
- tidak berisi secret internal
- memiliki version/release
- memiliki lisensi dan policy update/support
- dapat diaudit siapa yang memperoleh artifact

## 4.4 Pemisahan commerce dengan Payment Bot VIP transaction

Commerce platform **tidak boleh menyamakan** order/payment produk VIRALINMAS dengan transaksi VIP Payment Bot.

Keduanya memiliki domain berbeda:

- Payment Bot transaction = transaksi user untuk package/VIP pada bot.
- Commerce Order/Payment = transaksi customer untuk membeli/menyewa produk VIRALINMAS.

Integrasi boleh berbagi payment provider/abstraction di masa depan, tetapi state machine dan data domain tetap terpisah.

## 4.5 Order V1 state machine (kontrak domain, implemented P04)

- Status: `DRAFT` → `AWAITING_PAYMENT` → (`CANCELLED`); `DRAFT` → `CANCELLED`.
- `PAID` dicadangkan untuk finalisasi Commerce Payment terverifikasi; `EXPIRED` untuk alur expiry terkontrol. Keduanya tidak dapat di-set manual.
- Setelah submit, item dan total quote immutable; ubah quote = cancel order lama + buat order baru.
- Uang integer IDR, dihitung server-side (`subtotal == total`; tanpa diskon/pajak/fee di V1).
- Idempotency: `request_id` unik; replay sama → order sama; replay beda → konflik deterministik.
- Nominal order adalah quote yang disepakati owner, bukan harga publik produk (PUB-005 public pricing DONE).

## 4.6 Commerce Payment abstraction V1 (kontrak P05)

- `CommercePayment` hanya berelasi ke `CommerceOrder`; tidak ada FK ke `users`, Payment Bot transaction, atau transaction item.
- Status canonical: `INITIATED`, `PENDING`, `PAID`, `FAILED`, `CANCELLED`, `EXPIRED`; P05 hanya menyiapkan `INITIATED` dan optional provider attach menjadi `PENDING`.
- Reference `PAY-*` dan `request_id` unik; amount/currency disalin server-side dari order; maksimal satu payment aktif (`INITIATED`/`PENDING`) per order.
- Provider boundary netral melalui Protocol + request/result DTO + registry. P05 tidak mengintegrasikan gateway nyata, webhook, credential, atau public checkout.
- API P05 read-only untuk OWNER/ADMIN. Tidak ada create/retry/cancel/patch-status/Mark Paid melalui HTTP/admin; `PAID` tidak dapat dicapai dari flow P05.
- Implementasi P05 berstatus DONE / MERGED / STABLE ON MAIN @ `d9cfd49`: PostgreSQL disposable migration/constraint/concurrency proof dan browser QA nyata PASS di disposable environment. COM-008/COM-009 PROSES (sandbox implemented; real SUCCESS → PAID unproven).

---

# 5. Arsitektur Target

## 5.1 Gambaran besar

```text
Visitor / Customer / Owner
          │
          ▼
      Next.js Web
          │
          ▼
     FastAPI Platform
          │
 ┌────────┼─────────┐
 │        │         │
Identity Commerce Operations
 │        │         │
 └────────┴────┬────┘
              ▼
         PostgreSQL
              │
      Action / Outbox Queue
              │
        Workers / Runtimes
      ┌───────┼────────┐
      │       │        │
 Payment   Media   Menfess ...
   Bot      Bot      Bot
      │       │        │
      └──── Telegram API ────┐
                             │
                        Monitor Bot
```

## 5.2 Peran komponen

### Next.js Web

- public storefront
- customer portal
- admin/owner UI
- tidak menyimpan business logic kritis yang seharusnya ada di backend

### FastAPI

- API contract
- auth/session
- domain services
- validation
- audit
- orchestration
- enqueue action

### PostgreSQL

Single source-of-truth untuk domain platform dan domain bot yang sudah dimigrasikan.

### Worker/Outbox

Dipakai untuk side effect yang berisiko, terutama:

- Telegram mutations
- notification
- provisioning
- background finalization

Pattern utama:

`Web → API → atomic DB state → outbox/action → worker → external API → finalization`

### Bot runtime

Bot runtime tetap fokus pada interface Telegram dan event Telegram. Business rule yang sudah menjadi shared contract tidak boleh diduplikasi sembarangan.

## 5.3 Prinsip state machine

Domain kritis wajib memiliki status eksplisit. Contoh transaction approval:

`pending → processing → approved`

atau

`pending → processing → rejected`

Failure/retry tidak boleh diselesaikan dengan sekadar mengubah status secara manual tanpa audit.

---

# 6. Authentication, Identity, dan Roles

## 6.1 Development auth

Selama development lokal:

- username + password dummy/paten **boleh** digunakan.
- credential berasal dari environment variable, bukan hardcoded source.
- dev seed harus menolak berjalan di production.
- session tetap mengikuti praktik aman dasar.

Contoh:

```env
DEV_OWNER_USERNAME=dev-owner-local
DEV_OWNER_PASSWORD=ubah-dengan-password-dev-minimal-12-karakter
```

## 6.2 Production owner auth

Target production:

- owner login dengan **email terverifikasi + password**
- password disimpan sebagai hash kuat
- session HttpOnly/SameSite/Secure sesuai deployment
- login rate limiting
- password reset
- sensitive-action re-auth untuk aksi tertentu

## 6.3 Penambahan admin

Flow target:

`Owner request/add admin → status PENDING → approval dikirim ke email owner → owner approve → invitation ke admin → admin verify email → set password → ACTIVE`

Semua perubahan role/permission harus auditable.

## 6.4 Customer auth

Customer auth terpisah dari owner/admin auth.

Target utama:

- Telegram passwordless/deep-link verification
- `telegram_user_id` authoritative
- short-lived single-use login request
- session customer terpisah

---

# 7. Security Baseline

## 7.1 Prinsip

- least privilege
- deny by default untuk aksi berisiko
- secret tidak masuk source/PRD/log
- permission owner/admin/customer dipisahkan
- audit untuk mutation penting
- idempotency untuk action yang bisa retry
- external webhook harus diverifikasi signature-nya
- destructive operation membutuhkan confirmation dan/atau re-auth

## 7.2 Secret management

Yang dianggap secret:

- bot token
- Telegram session
- database password
- SMTP credential
- payment gateway secret
- signing key
- encryption key
- deployment credential

Tidak boleh disimpan plaintext dalam repository.

## 7.3 Audit

Audit minimal menyimpan:

- actor
- role
- action
- target entity
- before/after atau metadata perubahan
- timestamp
- source/channel
- correlation/request/action ID

---

# 8. Observability, Backup, dan Monitor Bot

## 8.1 Health model

Platform perlu model health/heartbeat untuk:

- API
- PostgreSQL
- Telegram worker
- bot runtime
- queue
- backup
- BotInstance rental
- disk/memory/process
- domain/TLS expiry bila relevan

## 8.2 Alert severity

Gunakan baseline:

- `INFO`
- `WARNING`
- `CRITICAL`

Contoh CRITICAL:

- PostgreSQL tidak dapat diakses
- Payment Bot down melewati threshold
- queue transaksi macet
- backup gagal berulang
- disk hampir penuh
- BotInstance customer critical down

## 8.3 Incident

Alert penting dapat menghasilkan Incident dengan:

- opened_at
- severity
- source
- description
- acknowledged_by/at
- resolved_by/at
- resolution note
- related action/log

## 8.4 Backup

Minimum production:

- PostgreSQL backup otomatis
- retention policy
- salinan off-server/off-machine
- alert jika backup gagal
- restore drill berkala di environment terisolasi

---

# 9. Payment Bot → Web Migration

## 9.1 Tujuan fase

Owner dapat menjalankan operasi harian Payment Bot dari Web secara aman tanpa bergantung pada owner panel Telegram lama.

## 9.2 Yang sudah menjadi baseline

Saat PRD v3.0 dibuat, baseline Web telah memiliki sebagian besar fondasi:

- FastAPI + Next.js
- PostgreSQL + Alembic
- auth/session/RBAC dasar
- audit log
- package management
- payment settings termasuk `main_caption`
- user/transaction read
- membership revoke/restore
- channel management dasar
- broadcast dasar
- blocklist
- Talent Payment Bot management
- Telegram action/outbox monitoring
- Batch 01 transaction decision queue telah lolos local check owner
- Batch 02 transaction worker/finalizer telah diimplementasikan dan menunggu/menjalani verifikasi lokal

## 9.3 Parity yang masih perlu diselesaikan

Prioritas setelah Batch 02:

1. Transaction recovery + staging/E2E harness.
2. Promo management.
3. Manual Sale / Manual Claim.
4. Support reply/close/reopen.
5. Rejoin/restore management.
6. Package/channel lifecycle policy, termasuk retire/delete guard.
7. Broadcast remaining parity.
8. Consolidated Payment User Control Center.
9. PostgreSQL migration rehearsal/shared roundtrip yang masih relevan.
10. Regression dan Telegram E2E.

## 9.4 Approval transaction contract

Approve tidak boleh hanya mengubah `status=approved`.

Flow target:

`pending → processing → exact transaction_items → resolve package → static link / create-reuse personal invite → Telegram delivery → finalization → promo consume → entitlement grant/extend → approved`

Reject:

`pending → processing → release promo bila perlu → kirim alasan → rejected`

Ambiguous Telegram delivery harus **fail-closed** dan membutuhkan recovery workflow; jangan auto resend jika delivery mungkin sudah terjadi.

## 9.5 Broadcast channel/group contract

Owner dapat merencanakan broadcast Web ke `Channel / Grup` selain audience user.
Kelayakan target tidak ditentukan oleh frontend atau sekadar keberadaan row registry.
Backend wajib memverifikasi kondisi strict-green yang sama pada discovery, planning,
dan tepat sebelum setiap attempt/retry worker: chat reachable bertipe group,
supergroup, atau channel; bot Payment admin/creator; memiliki izin invite dan
promote; dan untuk channel bot adalah creator atau memiliki izin post.

Planning menyimpan snapshot target dan fingerprint set target, tidak mengirim ke
Telegram. Worker tetap memakai sender broadcast canonical dan harus berhenti aman
bila izin hilang. `Test ke Saya` dan premium/custom emoji capture tetap
Telegram-native. Production/live Telegram tetap membutuhkan verifikasi terpisah.

## 9.6 Exit criteria Payment phase

- Operasi owner penting tidak lagi membutuhkan panel Telegram lama.
- Approve/reject aman dan E2E-tested.
- Tidak ada fuzzy package matching pada financial/access finalization.
- Retry/idempotency teruji.
- Promo/manual/support/rejoin memiliki Web parity.
- Recovery path terdokumentasi.
- Local/staging regression lulus.
- README dan checklist sesuai fakta implementasi.

---

# 10. Public Website dan Demo

## 10.1 Prinsip launch

Website publik baru diprioritaskan setelah Payment control plane dan operational safety cukup stabil.

## 10.2 Demo

Demo publik harus:

- memakai dummy/sandbox data
- tidak mengakses production DB
- tidak mengirim Telegram mutation nyata
- jelas diberi label Demo Mode
- memperlihatkan value produk tanpa membuka internal secret

Status: PUB-008 DONE / LOCAL VERIFIED (P06, `/demo` frontend-only synthetic).
PUB-006 + PUB-007 DONE / LOCAL VERIFIED (P07): hierarchy PRODUCT → PLAN →
OFFER diperjelas di product detail (explainer Rental vs Beli Source, selector
berlabel opsi pembelian/akses); reuse kontrak `offer_type` rental/source dan
`duration_days` kondisional; tanpa harga/licensing karangan, tanpa checkout,
tanpa PUB-005 final plan/capability comparison (public pricing sudah DONE; final plan/capability comparison tetap open decision).
PUB-009 + PUB-010 DONE / LOCAL VERIFIED (P08): route publik `/docs` (mulai,
katalog, Rental vs Source sebagai opsi, demo simulasi, order via Telegram)
dan `/faq` (6 kategori; hal belum final → "dikonfirmasi admin"); nav/footer
Docs + FAQ; tanpa harga/licensing/SLA/refund/legal karangan, tanpa admin
API/internal endpoint/secret. PUB-011 DONE (LEGAL-001).

## 10.3 Product catalog

Catalog harus data-driven dari Product/Plan/Capability/Offer, bukan hardcoded per halaman.

---

# 11. Rental Platform

## 11.1 Prinsip V1

V1 menggunakan **isolated BotInstance** per customer jika memungkinkan.

Tidak perlu membangun multi-tenant runtime kompleks dari awal.

## 11.2 Provisioning target

`Paid Order → Active Subscription → Provision BotInstance → Secure token/config → Start runtime → Health registration → Customer controls`

## 11.3 Customer controls

Customer hanya boleh mengubah field yang sudah dinyatakan aman oleh Product/Capability config schema.

Customer tidak mendapat shell/server access.

## 11.4 Lifecycle

Minimum:

- provisioning
- active
- stopped
- suspended
- expired
- cancelled
- failed
- decommissioned

Setiap state transition penting harus audited.

---

# 12. Source Sale

## 12.1 Artifact release

Source yang dijual bukan checkout dari repository development secara langsung.

Harus ada proses release:

- pilih version/tag
- sanitize source
- buang `.env`, token, test secret, internal URL, private docs
- generate artifact
- checksum/version metadata
- simpan release record

## 12.2 License dan delivery

Purchase harus menentukan:

- produk
- version/release
- license type
- tanggal pembelian
- support/update entitlement
- download/re-download policy

## 12.3 Non-goal

Source sale V1 tidak otomatis memberi customer akses ke seluruh internal repository/history.

---

# 13. Roadmap Utama

## Phase 0 — Governance dan dokumentasi

**Tujuan:** membangun satu source-of-truth sebelum scope terus membesar.

Deliverable:

- Master PRD aktif
- Master Checklist aktif
- struktur docs bersih
- README per project jelas
- workflow batch + Git commit lokal

Exit:

- owner menyetujui PRD sebagai arah utama
- dokumen lama ditandai historical/superseded

## Phase 1 — Payment Bot Web Control Plane

**Tujuan:** menyelesaikan migrasi operasi owner Payment Bot ke Web.

Urutan:

1. transaction recovery/staging verification
2. promo management
3. manual sale/manual claim
4. support actions
5. rejoin/restore management
6. package/channel lifecycle
7. broadcast remaining parity
8. Payment User Control Center
9. PostgreSQL rehearsal/shared roundtrip
10. regression/E2E

Exit:

- owner operations utama memiliki Web parity
- Telegram mutation memakai worker/audit
- recovery tersedia
- tidak ada critical parity gap

## Phase 2 — Operations Hardening + Monitor Bot

**Tujuan:** platform mudah dipelihara sebelum scope bisnis diperluas.

Deliverable:

- backup otomatis + restore drill
- health/heartbeat
- alert/incident
- queue/dead-letter SOP
- disk/memory/process monitoring
- Monitor Bot V1
- security hardening
- version/release visibility
- runbook operasional

## Phase 3 — Public Website + Product Catalog

**Tujuan:** meluncurkan public presence VIRALINMAS tanpa checkout kompleks terlebih dulu.

Deliverable:

- home
- products
- product detail
- pricing/plan/capability
- rent/source offer
- demo
- docs/FAQ
- privacy/terms/legal minimum sebelum commerce publik

## Phase 4 — Customer Identity + Commerce V1

**Tujuan:** menerima order software/rental dengan aman.

Deliverable:

- Telegram passwordless customer identity
- Order/OrderItem
- Payment abstraction
- gateway adapter
- webhook signature/idempotency
- purchase/subscription lifecycle
- customer portal core
- payment history/receipt
- support

## Phase 5 — Rental Platform + BotInstance

**Tujuan:** menjual hosted bot rental.

Deliverable:

- BotDefinition/release
- BotInstance
- isolated runtime provisioning
- secure token/config intake
- start/stop/status
- subscription expiry/renewal
- customer-safe configuration
- health integration
- rental product pertama berbasis Payment Bot

## Phase 6 — Source Sale V1

**Tujuan:** menjual source artifact secara aman.

Deliverable:

- versioned sanitized artifact
- purchase/license
- download entitlement
- support/update policy
- release history
- re-download policy

> Phase 5 dan 6 boleh ditukar bila owner memutuskan source sale lebih prioritas daripada rental hosted.

## Phase 7 — Media Bot Integration

Langkah:

1. audit source Media Bot
2. konfirmasi PRD khusus Media
3. mapping data/entity
4. web management module
5. shared identity/commerce integration
6. observability
7. product plan/offer jika dikomersialkan
8. E2E/staging
9. controlled deployment

## Phase 8 — Menfess dan produk bot berikutnya

Tujuan: membuktikan bot baru dapat memakai shared platform tanpa mendesain ulang identity, commerce, BotInstance, support, monitoring, dan audit.

## Phase 9 — Scale dan team

Hanya jika bisnis/usage membutuhkannya:

- granular permission matrix
- CI/CD
- automated deployment
- managed database / VPS lebih besar
- Redis/queue broker bila DB outbox tidak cukup
- secret manager lebih kuat
- multi-node monitoring
- review tenancy architecture

---

# 14. Baseline Project Saat Ini

## `payment-bot`

Peran:

- final business-logic reference Payment Bot saat ini
- harus stabil selama Web parity dibangun

Arah:

- PostgreSQL-capable shared architecture sudah ada pada development line
- expiry-aware entitlement merupakan baseline final
- Web mengikuti rule Payment Bot, bukan membuat versi konflik

## Legacy Payment snapshots

Peran:

- legacy production/reference
- migration/recovery reference
- disimpan di `_archive/` pada workspace lokal
- frozen untuk feature development normal dan tidak masuk active workspace

## `viralinmas-web`

Peran:

- project platform/Web aktif
- FastAPI + Next.js + PostgreSQL/Alembic
- control plane berkembang secara incremental

Snapshot saat PRD dibuat:

- Batch 01 Transaction Decision Queue: **DONE / lolos local owner check**
- Batch 02 Transaction Worker/Finalizer: **VERIFY** sampai local verification owner dicatat
- DEV auth: username/password dari environment
- PROD auth target: verified owner email + admin approval workflow

---

# 15. Non-Goals Fase Saat Ini

Sebelum Payment control plane dan operations hardening stabil, jangan memprioritaskan:

- rewrite semua bot ke webhook
- microservices
- Kubernetes
- multi-tenant runtime kompleks
- public free-trial infrastructure
- POS/kasir
- CI/CD besar
- Media Bot integration sebelum source audit
- coding Menfess tanpa PRD khusus
- membuka dangerous recovery action sebagai tombol admin biasa

---

# 16. Keputusan yang Dikunci PRD v3.0

| ID | Keputusan |
|---|---|
| D-001 | Target platform adalah PUBLIC + CUSTOMER + ADMIN dengan platform core bersama. |
| D-002 | Payment Bot menjadi prioritas pertama sampai Web parity aman. |
| D-003 | Runtime Telegram tidak perlu dipaksa diganti oleh Web. |
| D-004 | Telegram mutation dari Web memakai audited outbox/worker. |
| D-005 | Public browsing/demo guest-first. |
| D-006 | Target identity customer adalah Telegram passwordless dengan `telegram_user_id` authoritative. |
| D-007 | Auth owner/admin terpisah dari customer auth. |
| D-008 | Login owner production target: verified email + password/session. |
| D-009 | Penambahan admin membutuhkan approval owner dan seluruh perubahan permission diaudit. |
| D-010 | Model komersial: Product → Plan → Capability → Offer. |
| D-011 | Rental dan source purchase adalah Offer, bukan Product terpisah. |
| D-012 | Commerce Order/Payment dipisahkan dari transaction VIP Payment Bot. |
| D-013 | Rental menghasilkan Subscription + BotInstance. |
| D-014 | Source purchase menghasilkan Purchase + license/delivery entitlement. |
| D-015 | BotInstance rental awal mengutamakan isolasi daripada shared multi-tenancy kompleks. |
| D-016 | Monitor Bot adalah internal alert/query channel berbasis observability platform. |
| D-017 | Monitor Bot V1 read-only/acknowledge, bukan unrestricted remote control. |
| D-018 | Media Bot baru terintegrasi setelah fondasi Payment/operations stabil. |
| D-019 | Menfess membutuhkan PRD fungsional khusus sebelum implementasi. |
| D-020 | Setiap batch berakhir dengan audit, test, update docs/checklist, dan Git commit lokal. |
| D-021 | Git lokal sah sebagai active development source selama fase tanpa GitHub. |
| D-022 | Drive untuk versioned docs/backup, bukan pengganti Git history. |
| D-023 | Secret dan production data tidak boleh masuk PRD/repo/shareable ZIP. |
| D-024 | Infrastruktur scale hanya ditambah saat usage/metric membutuhkannya. |

---

# 17. Keputusan yang Masih Terbuka

## Product/commercial

- Nama plan final: Basic / Pro / Ultimate atau Basic / Pro / Full.
- Capability setiap plan.
- Pricing.
- Durasi rental.
- Durasi support/update source.
- Terms lisensi source.
- Produk mana yang rental, source sale, atau keduanya.

## Rental

- Field yang boleh dikonfigurasi customer per produk.
- UX onboarding bot token.
- Model isolasi runtime/database final setelah prototype pertama.
- Cancellation/grace-period.
- Backup policy data bot customer.
- Upgrade/downgrade.

## Commerce

- Payment gateway/provider (kandidat produksi: GoPay / GoPay Merchant bila akses API programmatik tersedia; kandidat sandbox/dev: KlikQRIS; final path/akses wajib diverifikasi; adapter wajib provider-neutral; integrasi dilarang sampai finalisasi).
- Refund/cancellation policy.
- Invoice/receipt requirement.
- Tax/legal requirement bila berlaku.

## Brand/public

- Final copy dan brand assets.
- Privacy/terms/legal content.
- Public support/contact channel.

## Future bots

- Audit source Media Bot final.
- Fungsional Menfess detail.
- Support Bot dan Monitor Bot tetap terpisah atau berbagi satu internal runtime.

---

# 18. Definisi Keberhasilan

Arah platform VIRALINMAS v1 dianggap berhasil ketika:

1. Operasi harian Payment Bot dapat dikelola aman dari Web.
2. Owner menerima alert gangguan operasional tanpa manual polling.
3. Visitor publik dapat memahami dan mencoba demo produk tanpa login.
4. Customer dapat login via Telegram dan melihat hubungan bisnis miliknya sendiri.
5. Order/payment commerce terpisah jelas dari transaction bot-specific.
6. Source purchase dapat dikirim secara aman dan auditable.
7. Rental dapat memprovision BotInstance terisolasi secara aman.
8. Media Bot dan Menfess dapat masuk melalui shared platform service tanpa redesign identity, commerce, support, monitoring, atau audit.
9. Setiap aksi kritis dapat ditelusuri melalui audit/action history.
10. Sistem tetap dapat dipelihara oleh solo developer tanpa infrastructure complexity yang tidak perlu.

---

# 19. Kebijakan Perubahan PRD

Versi dinaikkan dengan aturan:

- `3.0.x` — perbaikan wording, referensi checklist, klarifikasi; tanpa perubahan arsitektur.
- `3.x` — module/phase baru atau scope besar yang disetujui.
- `4.0` — perubahan fundamental model bisnis atau arsitektur.

Setiap perubahan PRD yang disetujui harus mencatat:

- tanggal
- keputusan
- alasan
- phase/project terdampak
- dampak migrasi
- approval owner

**Dokumen ini menjadi arah produk aktif mulai 10 September 2026.**
