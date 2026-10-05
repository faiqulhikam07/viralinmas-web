# VIRALINMAS MASTER PRD — OWNER EDITION

**Versi:** 3.1-draft-owner-readable  
**Bahasa:** Indonesia  
**Cakupan:** VIRALINMAS WEB/platform, commerce, portal customer, operasi internal, monitoring, rental/source foundation, dan integrasi bot.

Dokumen ini menjawab dua pertanyaan:

1. **Apa saja yang ingin dibangun?**
2. **Untuk task yang sudah selesai, sebenarnya apa yang sudah dibuat?**

Status OWNER hanya memakai:

- `DONE` — scope task sudah selesai sesuai batas yang dicatat.
- `PLAN` — akan dikerjakan, sedang dikerjakan, atau menunggu dependency/blocker.
- `PARKIR` — owner sengaja menunda; jangan dikerjakan sampai owner membuka lagi.

Catatan seperti `production belum`, `staging`, `automated test`, `merged`, atau `unverified` bukan status OWNER. Informasi itu ditulis pada bagian **Batas/Catatan** bila penting.

> Ringkasan cepat seluruh project ada di `VIRALINMAS_MASTER_CHECKLIST.md`. Task aktif saat ini ada di `docs/CURRENT_TASK.md`.

---

# 1. Visi Produk

VIRALINMAS diarahkan menjadi **platform operasi dan bisnis untuk bot Telegram/software VIRALINMAS**, bukan sekadar kumpulan bot.

Empat area utama:

1. **PUBLIC** — website/storefront untuk melihat produk, harga, demo, FAQ, legal, rental, dan beli source.
2. **CUSTOMER** — portal customer untuk login Telegram, order, payment, purchase, rental, download, dan support.
3. **ADMIN / OWNER** — control plane internal untuk Payment Bot, customer, commerce, audit, monitoring, support, dan operasi platform.
4. **PLATFORM CORE** — identity, commerce, bot registry, queue/outbox, audit, monitoring, backup, dan shared data.

Prinsip utama:

- payment dan akses harus aman lebih dulu daripada UI cantik;
- OWNER adalah otoritas tertinggi;
- ADMIN memakai permission terbatas;
- aksi sensitif harus auditable dan fail-closed;
- visitor publik sebisa mungkin tidak dipaksa login;
- customer identity diprioritaskan Telegram-native/passwordless;
- runtime bot tetap boleh berdiri sendiri bila lebih aman/sederhana;
- jangan menambah kompleksitas infrastruktur sebelum benar-benar dibutuhkan.

---

# 2. Area Pengguna

## 2.1 PUBLIC

Tujuan:

- menjelaskan VIRALINMAS dan produknya;
- menampilkan katalog, plan, capability, offer, demo, docs, FAQ, legal;
- menawarkan Rental dan Beli Source;
- guest-first: login baru diminta saat benar-benar perlu.

Route utama yang sudah/direncanakan:

`/`, `/products`, `/products/[slug]`, `/pricing`, `/demo`, `/docs`, `/faq`, `/privacy`, `/terms`, `/refund-policy`, `/contact`, `/checkout/...`, `/login`.

## 2.2 CUSTOMER

Target customer portal:

- login Telegram passwordless;
- melihat order dan payment sendiri;
- melihat purchase/source entitlement sendiri;
- melihat rental/subscription sendiri;
- download yang memang berhak diakses;
- support;
- tidak pernah mendapatkan secret/internal data customer lain.

## 2.3 ADMIN / OWNER

OWNER mengelola platform dan aksi sensitif. ADMIN hanya memperoleh permission yang diberikan.

Area utama:

- customer;
- catalog/product/plan/offer;
- orders/payments;
- Payment Bot operations;
- bot/fleet;
- monitoring/incident;
- support;
- admin/permission;
- audit/settings.

---

# 3. MODEL PRODUK & COMMERCE

Model utama:

`Product → Plan → Capability → Offer`

- **Product**: produk logis seperti Payment Bot, Media Bot, Menfess Bot.
- **Plan**: tier produk.
- **Capability**: kemampuan/feature stabil.
- **Offer**: cara memperoleh produk, misalnya `RENTAL` atau `SOURCE_PURCHASE`.

Rental dan Beli Source bukan Product terpisah.

Commerce platform juga **terpisah dari transaksi VIP Payment Bot**. Order/payment untuk membeli produk VIRALINMAS tidak boleh bercampur dengan transaction package/VIP milik Payment Bot.

---

# 4. DAFTAR TASK & HASIL IMPLEMENTASI

Bagian ini adalah katalog detail task owner. Bukti commit/test lengkap tetap berada di Git history, test, CHANGELOG, dan audit docs supaya PRD tidak berubah menjadi log teknis panjang.

## A. Tata Kelola & Repository

| ID | Status | Isi / hasil |
|---|---|---|
| GOV-001 | DONE | Master PRD menjadi arah produk utama. |
| GOV-002 | DONE | Master Checklist tersedia sebagai dashboard status owner. |
| GOV-003 | DONE | Workflow branch task → test/CI → review/merge ditetapkan. |
| GOV-004 | DONE | Aturan update dokumentasi ditetapkan; README bukan task log. |
| GOV-005 | DONE | Docs dipisah ke area PRD, architecture, project, audit, archive, runbook, dan owner tools. |
| GOV-006 | DONE | Dokumen historis dipisahkan dari policy aktif. |
| GOV-007 | PLAN | Artifact PRD/DOCX di Drive dapat dibuat bila owner membutuhkannya. |
| GOV-008 | DONE | Panduan fresh-PC/warnet/laptop baru tersedia di `docs/tools-owner/START_HERE.md`. |
| DEPLOY-001 | DONE | Contract environment/deploy sudah dipisahkan dari dev; Netlify storefront dan VPS/API contract terdokumentasi tanpa melakukan deploy. |
| REP-001 | DONE | `payment-bot` ditetapkan sebagai repo Payment Bot canonical. |
| REP-002 | DONE | Legacy Payment snapshot dipertahankan sebagai history/reference, bukan development utama. |
| REP-003 | DONE | `viralinmas-web` ditetapkan sebagai platform/control-plane aktif. |
| REP-004 | DONE | Setiap repo memiliki Git history sendiri. |
| REP-005 | PLAN | Normalisasi remote/ownership/naming GitHub belum perlu dipaksakan sekarang. |
| REP-006 | DONE | Standard local workspace/repo naming sudah ditetapkan. |

### Batas

Production, tag/release, credential provider, dan destructive action tetap membutuhkan izin owner yang sesuai.

---

## B. Payment Bot → Web Control

Tujuan domain ini: owner bisa menjalankan operasi utama Payment Bot dari Web tanpa memindahkan seluruh pengalaman user Telegram ke Web.

| ID | Status | Isi / hasil |
|---|---|---|
| PAY-001 | DONE | Daftar/detail user Payment dapat dibaca dari Web. |
| PAY-002 | DONE | Daftar/detail transaction tersedia. |
| PAY-003 | DONE | Queue approve/reject transaction tersedia. |
| PAY-004 | DONE | Worker/finalizer approve-reject dibuat; side effect tidak hanya mengubah status DB. |
| PAY-005 | DONE | Recovery/manual resolution untuk transaction bermasalah tersedia dan dibuat fail-closed. |
| PAY-006 | DONE | Package create/edit/visibility tersedia. |
| PAY-007 | DONE | Package lifecycle aman: retire/reactivate; hard delete berbahaya tidak dibuka sebagai aksi biasa. |
| PAY-008 | DONE | Payment settings termasuk `main_caption` tersedia. |
| PAY-009 | DONE | Membership revoke/restore tersedia. |
| PAY-010 | DONE | Blocklist management tersedia. |
| PAY-011 | DONE | Talent management tersedia. |
| PAY-012 | DONE | Promo CRUD/lifecycle, quota/reservation, validasi promo, dan audit tersedia. |
| PAY-013 | DONE | Manual Sale dan Manual Claim tersedia, termasuk replay/idempotency dan audit. |
| PAY-014 | DONE | Support read tersedia. |
| PAY-015 | DONE | Support reply/close/reopen tersedia dengan outbox/worker dan konfirmasi aman. |
| PAY-016 | DONE | Rejoin/restore management tersedia termasuk blocker inspection dan approve/reject. |
| PAY-017 | DONE | Channel lifecycle tersedia dengan retire/reactivate dan guard untuk channel terikat/inactive. |
| PAY-018 | DONE | Broadcast Web parity selesai untuk audience yang disepakati; splitting HTML/media dan lifecycle dijaga aman. |
| PAY-019 | DONE | Telegram action monitoring tersedia. |
| PAY-020 | DONE | Audit trail operasi Payment tersedia. |
| PAY-021 | DONE | Recovery berbahaya tetap guarded; tidak ada fuzzy package matching/fallback unsafe. |
| PAY-022 | DONE | Broadcast selective parity dirapikan; historical audience tetap readable tanpa membuka write baru yang tidak diinginkan. |
| PAY-023 | DONE | Broadcast channel/group ditambah dengan rule strict-green backend sebelum planning dan setiap attempt worker. |

### Yang berarti `DONE` di sini

Scope code/control-plane dan verifikasi development untuk operasi tersebut selesai. Ini **bukan klaim bahwa seluruh fitur sudah production-deployed atau live Telegram-diverifikasi**.

---

## C. Auth & Security

| ID | Status | Isi / hasil |
|---|---|---|
| AUTH-001 | DONE | DEV owner credential berasal dari environment, bukan hardcoded source. |
| AUTH-002 | DONE | DEV seed menolak production mode. |
| AUTH-003 | DONE | Contract owner login verified-email + password tersedia; password reset provider-neutral juga ada. |
| AUTH-004 | DONE | Owner email verification memakai token single-use/hashed dengan audit. |
| AUTH-005 | DONE | Admin memiliki state PENDING / INVITED / ACTIVE dan belum punya privilege sebelum aktivasi. |
| AUTH-006 | DONE | Penambahan admin membutuhkan approval OWNER. |
| AUTH-007 | DONE | Admin invitation → verify email → set password → ACTIVE tersedia. |
| AUTH-008 | DONE | Granular ADMIN permissions tersedia; OWNER tetap root authority. |
| AUTH-009 | DONE | Login rate limit server-side/DB-backed tersedia. |
| AUTH-010 | DONE | Fresh OWNER password re-auth melindungi aksi sensitif yang dikontrak; password tidak masuk domain payload/audit. |
| AUTH-011 | DONE | Customer Telegram passwordless identity: challenge/proof/replay protection/single-use session exchange/rate limit tersedia. |

### Batas

Live email provider dan rollout production tetap pekerjaan environment/production terpisah, bukan alasan membuat status owner tambahan seperti `DONE LOCAL`.

---

## D. Operations, Backup & Monitoring

| ID | Status | Isi / hasil |
|---|---|---|
| OPS-001 | DONE | Unified health/heartbeat model untuk komponen platform. |
| OPS-002 | DONE | Alert severity INFO/WARNING/CRITICAL + dedupe. |
| OPS-003 | DONE | Incident open/ack/resolved + audit. |
| OPS-004 | DONE | PostgreSQL backup command, checksum/manifest, retention baseline, dan identity guard tersedia. |
| OPS-005 | PLAN | Off-server backup abstraction ada, tetapi provider cloud/Drive nyata belum final. |
| OPS-006 | DONE | Restore drill isolated tersedia dan gagal secara aman pada backup corrupt/migration unsafe. |
| OPS-007 | DONE | Queue/dead-letter health summary/SOP tersedia. |
| OPS-008 | DONE | Disk/memory/process monitoring tersedia. |
| OPS-009 | DONE | TLS/domain expiry monitoring tersedia. |
| OPS-010 | DONE | Release/version/database-revision monitoring tersedia. |
| MON-001 | DONE | Monitor Bot skeleton + config namespace sendiri. |
| MON-002 | DONE | `/status` tersedia. |
| MON-003 | DONE | `/bots` tersedia. |
| MON-004 | DONE | `/alerts` tersedia. |
| MON-005 | DONE | `/queues` tersedia. |
| MON-006 | DONE | `/backups` tersedia. |
| MON-007 | DONE | `/incidents` tersedia. |
| MON-008 | DONE | Critical notification punya durable dedupe/backoff agar tidak flood. |
| MON-009 | DONE | Ack alert/incident tersedia dan audited. |
| MON-010 | PARKIR | Remote destructive controls tidak termasuk target V1. |

---

## E. Website Publik / Storefront

| ID | Status | Isi / hasil |
|---|---|---|
| PUB-001 | DONE | Public/Auth/Admin route dipisahkan jelas. |
| PUB-002 | DONE | Home/brand page gaya SaaS tersedia. |
| PUB-003 | DONE | Product catalog data-driven tersedia. |
| PUB-004 | DONE | Payment Bot product page data-driven tersedia. |
| PUB-005 | DONE | Public pricing Payment Bot tersedia dari catalog data. |
| PUB-006 | DONE | Rental dijelaskan sebagai Offer, bukan produk palsu terpisah. |
| PUB-007 | DONE | Beli Source dijelaskan sebagai opsi ownership tanpa mengarang license terms. |
| PUB-008 | DONE | Demo mode memakai data synthetic dan tidak menyentuh DB/Telegram/payment nyata. |
| PUB-009 | DONE | Public docs tersedia. |
| PUB-010 | DONE | FAQ tersedia. |
| PUB-011 | DONE | Privacy, terms, refund policy, contact baseline tersedia. |
| PUB-012 | DONE | Responsive/mobile QA baseline selesai. |

---

## F. Commerce Core & Customer Portal

| ID | Status | Isi / hasil |
|---|---|---|
| COM-001 | DONE | Customer domain terpisah dari Payment Bot `users`; Telegram user ID menjadi identity stabil. |
| COM-002 | DONE | Product CRUD/lifecycle tersedia. |
| COM-003 | DONE | ProductPlan CRUD/sort/lifecycle tersedia. |
| COM-004 | DONE | Capability registry + plan assignment tersedia. |
| COM-005 | DONE | ProductOffer `RENTAL` / `SOURCE` tersedia dengan server-side price. |
| COM-006 | DONE | Commerce Order/OrderItem terpisah dari Payment Bot transaction; quote immutable dan idempotent. |
| COM-007 | DONE | Provider-neutral CommercePayment abstraction tersedia. |
| COM-008 | PLAN | Payment gateway adapter sudah banyak diimplementasikan/diuji, tetapi real provider acceptance belum ditutup. KlikQRIS MY PG branch memiliki automated/migration proof; real MY PG sandbox contract masih menunggu kejelasan provider. |
| COM-009 | PLAN | Verified/idempotent webhook sudah diimplementasikan untuk provider yang dikerjakan; real provider callback→canonical PAID masih menjadi acceptance yang belum selesai. |
| COM-010 | PLAN | Public checkout sudah ada secara provider-neutral; real provider SUCCESS→webhook→PAID belum ditutup. |
| COM-011 | DONE | Source-code purchase/delivery entitlement foundation tersedia: owned entitlement, metadata release, gated download boundary, relational safety. |
| COM-012 | DONE | Rental subscription/entitlement foundation tersedia: duration snapshot, paid-time start/expiry, owned rental read, concurrency safety. |
| COM-013 | DONE | Customer Telegram login request/challenge tersedia. |
| COM-014 | DONE | Customer session HttpOnly/SameSite melalui verified exchange tersedia. |
| COM-015 | PLAN | `/app` customer dashboard masih perlu diselesaikan menjadi pengalaman final. |
| COM-016 | PLAN | Order/payment history sudah punya read foundation tetapi belum dianggap portal final. |
| COM-017 | PLAN | Purchase/download UI/boundary ada sebagian; sanitized artifact storage/delivery final belum diputuskan. |
| COM-018 | PLAN | Rental/subscription view ada sebagian; customer portal final/deployment belum ditutup. |
| COM-019 | PLAN | Customer support di portal belum selesai. |
| COM-020 | PLAN | Refund/cancel/expire lifecycle commerce belum final. |

### Payment Gateway saat ini

Payment Gateway tetap `PLAN`, bukan `DONE`, karena acceptance provider nyata belum selesai. Code/test yang sudah hijau tetap dipertahankan; blocker provider dicatat di `CURRENT_TASK` saat task gateway aktif lagi.

---

## G. Rental Platform

Target lifecycle:

`Customer → Order → Payment → RentalEntitlement/Subscription → BotInstance → Runtime`

| ID | Status | Isi / hasil |
|---|---|---|
| RENT-001 | DONE | BotDefinition/release metadata foundation tersedia. |
| RENT-002 | DONE | BotInstance control-plane metadata tersedia; OWNER mutation / ADMIN read. |
| RENT-002A | DONE | RentalEntitlement dapat dihubungkan secara canonical ke maksimal satu BotInstance dengan constraint/concurrency safety. |
| RENT-003 | PARKIR | Version/release tracking lanjutan untuk upgrade safety. |
| RENT-004 | PARKIR | Isolated instance provisioning. |
| RENT-005 | PARKIR | Secure bot-token intake; token tidak boleh plaintext setelah save. |
| RENT-006 | PARKIR | Customer-safe configuration UI berdasarkan capability/schema. |
| RENT-007 | PARKIR | Runtime start/stop/status yang guarded. |
| RENT-008 | PARKIR | Subscription expiry/suspension lifecycle runtime. |
| RENT-009 | PARKIR | Fleet health integration ke monitoring. |
| RENT-010 | PARKIR | Produk rental pertama berbasis Payment Bot. |

### Prinsip rental V1

Utamakan isolated BotInstance per customer dibanding shared multi-tenant runtime kompleks. Customer tidak mendapatkan shell/server access.

---

## H. Source Code Sales

Target lifecycle:

`Customer → Order → Payment → Purchase → License/Delivery Entitlement → Versioned Download`

Foundation entitlement sudah tersedia melalui COM-011. Continuation source sale sengaja diparkir.

| ID | Status | Isi / hasil |
|---|---|---|
| SRC-001 | PARKIR | Proses membuat sanitized source artifact. |
| SRC-002 | PARKIR | Release/version metadata yang auditable. |
| SRC-003 | PARKIR | Final Source Purchase entity/flow di atas foundation commerce. |
| SRC-004 | PARKIR | License model/terms. |
| SRC-005 | PARKIR | Controlled download final. |
| SRC-006 | PARKIR | Re-download policy. |
| SRC-007 | PARKIR | Support/update entitlement. |
| SRC-008 | PARKIR | Artifact checksum/integrity. |

Source yang dijual tidak boleh berupa checkout langsung dari development repository dan tidak boleh membawa `.env`, token, internal URL, atau private docs.

---

## I. Media Bot & Integrasi WEB

Source bot MEDIA dikerjakan di repository MEDIA. Daftar di bawah adalah roadmap produk yang harus dikonfirmasi dari source MEDIA sebelum Web integration.

| ID | Status | Isi / target |
|---|---|---|
| MEDIA-001 | PLAN | Audit source Media Bot dilakukan di repo MEDIA. |
| MEDIA-002 | PLAN | PRD khusus Media disesuaikan dengan source aktual. |
| MEDIA-003 | PLAN | Deep-link media. |
| MEDIA-004 | PLAN | Force subscribe. |
| MEDIA-005 | PLAN | Channel management public/private. |
| MEDIA-006 | PLAN | Media/category CRUD. |
| MEDIA-007 | PLAN | Staged upload. |
| MEDIA-008 | PLAN | Auto-post scheduler. |
| MEDIA-009 | PLAN | Caption/default caption management. |
| MEDIA-010 | PLAN | Broadcast. |
| MEDIA-011 | PLAN | Auto-delete scheduler. |
| MEDIA-012 | PLAN | Activity log/statistics. |
| MEDIA-013 | PARKIR | MEDIA → WEB integration menunggu repo MEDIA mature dan owner membuka integrasi. |

Status source MEDIA yang sesungguhnya harus dibaca dari repo MEDIA, bukan ditebak dari repo WEB.

---

## J. Menfess Bot & Integrasi WEB

Source Menfess dikerjakan di repository MENFESS. Web tidak boleh mengarang flow Menfess sebelum PRD/source repo tersebut jelas.

| ID | Status | Isi / target |
|---|---|---|
| MEN-001 | PLAN | Dedicated Menfess PRD di repo MENFESS. |
| MEN-002 | PLAN | Submission lifecycle. |
| MEN-003 | PLAN | Moderation. |
| MEN-004 | PLAN | Anti-spam/rate limit. |
| MEN-005 | PLAN | Privacy/anonymity policy. |
| MEN-006 | PLAN | Token/credit/payment model bila memang dipakai. |
| MEN-007 | PLAN | Delivery/channel behavior. |
| MEN-008 | PLAN | Admin controls. |
| MEN-009 | PLAN | Analytics. |
| MENFESS → WEB | PARKIR | Integrasi Web menunggu repo Menfess siap dan owner membuka task integrasi. |

---

# 5. ROADMAP OWNER YANG SEDERHANA

Roadmap bukan task aktif otomatis.

1. **Fondasi WEB / Payment Web / Auth / Public / Monitoring** — mayoritas `DONE`.
2. **Payment Gateway Commerce** — `PLAN`, menunggu penutupan provider acceptance.
3. **Customer Portal** — `PLAN`, kandidat fokus setelah gateway cukup jelas.
4. **Off-server Backup/Ops** — `PLAN`.
5. **Rental Platform continuation** — `PARKIR`.
6. **Source Code Sales continuation** — `PARKIR`.
7. **MEDIA → WEB** — `PARKIR` sampai MEDIA siap.
8. **MENFESS → WEB** — `PARKIR` sampai MENFESS siap.
9. **Production deploy/migration** — `PARKIR` sampai owner memberi izin eksplisit.

---

# 6. KEPUTUSAN PRODUK YANG SUDAH DIKUNCI

- Platform terdiri dari PUBLIC + CUSTOMER + ADMIN/OWNER + shared platform core.
- Payment Bot adalah referensi bisnis penting dan Web mengambil alih owner control secara bertahap.
- Runtime Telegram tidak dipaksa diganti oleh Web.
- Telegram mutation dari Web memakai audited queue/outbox/worker bila relevan.
- Public browsing/demo guest-first.
- Customer identity utama Telegram passwordless dengan `telegram_user_id` authoritative.
- Owner/admin auth terpisah dari customer auth.
- Model commerce: Product → Plan → Capability → Offer.
- Rental dan Beli Source adalah Offer, bukan Product berbeda.
- Commerce Order/Payment terpisah dari Payment Bot VIP transaction.
- Rental menghasilkan entitlement/subscription + BotInstance.
- Source purchase menghasilkan purchase + license/delivery entitlement.
- Rental V1 mengutamakan isolasi instance.
- Monitor Bot V1 read/ack, bukan unrestricted remote shell/destructive control.
- Integrasi MEDIA/MENFESS tidak dimulai hanya dari asumsi; source/PRD repo terkait harus jelas lebih dulu.
- Secret/production data tidak boleh masuk repo/docs/shareable artifact.

---

# 7. KEPUTUSAN YANG MASIH TERBUKA

## Product / Commercial

- nama plan final;
- capability setiap plan;
- pricing yang belum dikunci;
- durasi rental;
- support/update source;
- license terms source;
- produk mana yang rental/source/keduanya.

## Commerce

- provider production final;
- penutupan real provider E2E;
- refund/cancellation policy;
- invoice/receipt/tax requirement jika diperlukan.

## Rental

- customer-configurable fields;
- UX onboarding bot token;
- runtime isolation/database model final;
- grace period/cancellation;
- upgrade/downgrade;
- backup policy data customer bot.

## Public / Brand

- final copy/brand assets bila ingin direvisi;
- support/contact channel final.

## Bot berikutnya

- readiness MEDIA;
- PRD/function Menfess final;
- kapan integrasi kedua bot dibuka di WEB.

---

# 8. BATAS PRODUK & KEAMANAN

- GitHub `main` bukan bukti production sudah terdeploy.
- `DONE` pada task development tidak otomatis berarti production verified.
- Production/VPS/live provider memerlukan izin owner sesuai aturan repo.
- Secret tidak boleh disimpan plaintext di PRD, repo, issue, test fixture, atau report.
- Customer tidak boleh melihat data customer lain atau secret internal.
- Tidak ada manual `Mark Paid` publik untuk menggantikan webhook/provider verification.
- Jangan membuat task baru hanya karena task tersebut ada di roadmap PRD.

---

# 9. CARA UPDATE DOKUMEN INI

Update PRD hanya ketika:

- owner mengubah arah produk;
- scope task berubah;
- task selesai dan hasil implementasinya perlu dicatat;
- keputusan produk dibuka/dikunci;
- batas produk/security berubah.

Jangan menaruh riwayat test/commit panjang di PRD. Bukti teknis detail tetap disimpan di Git history, test suite, CHANGELOG, atau audit docs.

**Untuk pemakaian harian:** buka Master Checklist dulu, lalu Current Task, baru PRD jika ingin melihat detail seluruh task.
