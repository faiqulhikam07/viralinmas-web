# VIRALINMAS MASTER PRD — OWNER EDITION

**Versi:** 3.1  
**Bahasa:** Indonesia  
**Cakupan:** VIRALINMAS WEB/platform, commerce, portal customer, operasi internal, monitoring, rental/source foundation, dan integrasi bot.

Dokumen ini menjawab:

1. Apa saja yang ingin dibangun?
2. Apa isi task yang sudah selesai?
3. Apa yang masih direncanakan atau sengaja diparkir?

Status OWNER hanya:

- `DONE` — scope task selesai sesuai batas yang dicatat.
- `PLAN` — masih ada pekerjaan yang akan/harus diselesaikan.
- `PARKIR` — OWNER sengaja menunda; jangan dikerjakan sampai dibuka kembali.

> Ringkasan cepat ada di `VIRALINMAS_MASTER_CHECKLIST.md`. Task aktif ada di `docs/CURRENT_TASK.md`. Riwayat test/commit teknis tetap di Git, CI, CHANGELOG, dan audit docs.

---

# 1. VISI PRODUK

VIRALINMAS diarahkan menjadi platform operasi dan bisnis untuk bot Telegram/software VIRALINMAS, bukan sekadar kumpulan bot.

Empat area utama:

- **PUBLIC** — website/storefront produk, harga, demo, docs, FAQ, legal.
- **CUSTOMER** — portal customer untuk login Telegram, order, payment, purchase, rental, download, dan support.
- **ADMIN / OWNER** — control plane internal untuk bot, customer, commerce, audit, monitoring, support, dan operasi bisnis.
- **PLATFORM CORE** — identity, commerce, bot registry, queue/outbox, audit, monitoring, backup, dan shared data.

Prinsip utama:

- keamanan payment/akses lebih penting daripada polish UI;
- OWNER adalah otoritas tertinggi;
- ADMIN memakai permission terbatas;
- aksi sensitif harus auditable dan fail-closed;
- public browsing guest-first;
- identitas customer diprioritaskan Telegram-native/passwordless;
- runtime bot boleh tetap mandiri bila lebih aman/sederhana;
- jangan menambah kompleksitas infrastruktur sebelum benar-benar dibutuhkan.

---

# 2. MODEL PRODUK & COMMERCE

Model produk:

`Product → Plan → Capability → Offer`

- **Product** — produk logis seperti Payment Bot, Media Bot, Menfess Bot.
- **Plan** — tier produk.
- **Capability** — kemampuan/feature stabil.
- **Offer** — cara memperoleh produk, misalnya Rental atau Beli Source.

Commerce platform dipisahkan dari transaksi VIP Payment Bot. Order/payment produk VIRALINMAS tidak boleh bercampur dengan transaction package/VIP milik Payment Bot.

### Kebijakan pembayaran seluruh WEB — keputusan OWNER 2026-10-09

- **Satu pengaturan metode pembayaran global WEB** berlaku bagi seluruh checkout WEB (rental, jual source, maupun layanan lain), tanpa metode berbeda per produk/jenis bot.
- OWNER nantinya dapat ON/OFF **masing-masing metode** dari dashboard: QRIS manual (gambar), DANA manual, dan Payment Gateway bila suatu hari sudah disetujui/terintegrasi. Rekening/e-wallet tambahan masih opsi yang belum final. Pengaturan harus disimpan aman dan ditegakkan di backend, bukan hanya disembunyikan di frontend.
- Konfigurasi QRIS/DANA/PG di **masing-masing Telegram Bot tetap mandiri**; WEB tidak mengubah konfigurasi/flow transaksi bot. Checkout WEB tetap memakai CommerceOrder/CommercePayment WEB.
- Pembayaran manual dapat selalu dipilih atau menjadi fallback saat PG gangguan, **hanya jika OWNER mengaktifkan metodenya**. Jika status PG pending/timeout/ambigu, lakukan pemeriksaan/reconciliation sebelum mengalihkan metode supaya tidak menimbulkan pembayaran dan entitlement ganda.
- Perubahan setting sensitif: hanya OWNER, re-auth/konfirmasi, audit sebelum/sesudah, validasi rekening/QRIS/instruksi, dan fail-closed ketika konfigurasi belum siap. Metode OFF menolak checkout **baru** tetapi tidak membatalkan transaksi lama atau menghalangi review bukti lama. Eligibility/allowlist produk siap-jual tetap diperlukan.
- **Batas implementasi:** QRIS/DANA manual dan review OWNER sudah ada di COM-007. `VIR-WEB-010` **DONE pada source repo setelah verifikasi Kilo lokal dan PostgreSQL VPS terisolasi**; dashboard toggle QRIS/DANA global tersedia, default OFF sampai OWNER mengaktifkan metode yang konfigurasinya valid. Source belum dideploy. PG nyata COM-008–010 tetap **PARKIR**, tidak otomatis dibuka oleh keputusan ini.

---

# 3. DAFTAR TASK & HASIL IMPLEMENTASI

## A. Tata Kelola & Repository

| ID | Status | Isi / hasil |
|---|---|---|
| GOV-001 | DONE | Master PRD menjadi arah produk utama. |
| GOV-002 | DONE | Master Checklist menjadi dashboard ringkas OWNER. |
| GOV-003 | DONE | Workflow branch task → test/CI → merge ditetapkan. |
| GOV-004 | DONE | Aturan update docs ditetapkan; README bukan task log. |
| GOV-005 | DONE | Docs dipisahkan ke area PRD, architecture, project, audit, archive, runbook, dan owner tools. |
| GOV-006 | DONE | Dokumen historis dipisahkan dari policy aktif. |
| GOV-007 | PLAN | Artifact PRD/DOCX di Drive dapat dibuat jika OWNER membutuhkannya. |
| GOV-008 | DONE | Panduan fresh-PC/warnet/laptop baru tersedia. |
| DEPLOY-001 | DONE | Contract environment/deploy terdokumentasi tanpa menganggap GitHub main sebagai production. |
| REP-001 | DONE | `payment-bot` ditetapkan sebagai repo Payment Bot canonical. |
| REP-002 | DONE | Legacy Payment snapshot dipertahankan sebagai history/reference. |
| REP-003 | DONE | `viralinmas-web` ditetapkan sebagai platform/control-plane aktif. |
| REP-004 | DONE | Setiap repo memiliki Git history sendiri. |
| REP-005 | PLAN | Normalisasi remote/ownership/naming GitHub belum menjadi prioritas final. |
| REP-006 | DONE | Standard local workspace/repo naming ditetapkan. |

---

## B. Payment Bot → Web Control

Tujuan: operasi owner utama Payment Bot dapat dilakukan dari Web tanpa memindahkan seluruh pengalaman user Telegram ke Web.

| ID | Status | Isi / hasil |
|---|---|---|
| PAY-001 | DONE | Daftar/detail user Payment tersedia di Web. |
| PAY-002 | DONE | Daftar/detail transaction tersedia. |
| PAY-003 | DONE | Queue approve/reject transaction tersedia. |
| PAY-004 | DONE | Worker/finalizer approve-reject menangani side effect/finalisasi, bukan sekadar mengubah status DB. |
| PAY-005 | DONE | Recovery/manual resolution transaction bermasalah tersedia dan fail-closed. |
| PAY-006 | DONE | Package create/edit/visibility tersedia. |
| PAY-007 | DONE | Package lifecycle aman: retire/reactivate; hard delete berbahaya tidak menjadi aksi biasa. |
| PAY-008 | DONE | Payment settings termasuk `main_caption` tersedia. |
| PAY-009 | DONE | Membership revoke/restore tersedia. |
| PAY-010 | DONE | Blocklist management tersedia. |
| PAY-011 | DONE | Talent management tersedia. |
| PAY-012 | DONE | Promo CRUD/lifecycle, quota/reservation, validasi, dan audit tersedia. |
| PAY-013 | DONE | Manual Sale dan Manual Claim tersedia dengan replay/idempotency dan audit. |
| PAY-014 | DONE | Support read tersedia. |
| PAY-015 | DONE | Support reply/close/reopen tersedia dengan outbox/worker dan konfirmasi aman. |
| PAY-016 | DONE | Rejoin/restore management tersedia termasuk blocker inspection dan approve/reject. |
| PAY-017 | DONE | Channel lifecycle tersedia dengan retire/reactivate dan guard channel terikat/inactive. |
| PAY-018 | DONE | Broadcast Web parity selesai untuk audience yang disepakati; splitting HTML/media dan lifecycle dijaga aman. |
| PAY-019 | DONE | Telegram action monitoring tersedia. |
| PAY-020 | DONE | Audit trail operasi Payment tersedia. |
| PAY-021 | DONE | Dangerous recovery tetap guarded; tidak ada fuzzy package matching/fallback unsafe. |
| PAY-022 | DONE | Broadcast selective parity dirapikan; compatibility historical tetap dijaga. |
| PAY-023 | DONE | Broadcast channel/group memakai rule strict-green backend sebelum planning dan setiap attempt worker. |

**Batas:** `DONE` di domain ini berarti scope source/control-plane dan verifikasi development selesai. Production/live Telegram tetap fase terpisah.

---

## C. Auth & Security

| ID | Status | Isi / hasil |
|---|---|---|
| AUTH-001 | DONE | DEV owner credential berasal dari environment, bukan hardcoded source. |
| AUTH-002 | DONE | DEV seed menolak production mode. |
| AUTH-003 | DONE | Contract OWNER verified-email + password dan password reset provider-neutral tersedia. |
| AUTH-004 | DONE | Owner email verification memakai token single-use/hashed dan audit. |
| AUTH-005 | DONE | ADMIN memiliki state PENDING / INVITED / ACTIVE; belum memiliki privilege sebelum aktivasi. |
| AUTH-006 | DONE | Penambahan ADMIN membutuhkan approval OWNER. |
| AUTH-007 | DONE | Invitation → verify email → set password → ACTIVE tersedia. |
| AUTH-008 | DONE | Granular ADMIN permissions tersedia; OWNER tetap root authority. |
| AUTH-009 | DONE | Login rate limit server-side/DB-backed tersedia. |
| AUTH-010 | DONE | Fresh OWNER-password re-auth melindungi aksi sensitif yang dikontrak; password tidak masuk domain payload/audit. |
| AUTH-011 | DONE | Customer Telegram passwordless identity memiliki challenge, proof verification, replay protection, single-use exchange, session, dan rate limit. |

**Batas:** live email provider dan rollout production tidak termasuk klaim `DONE` development di atas.

---

## D. Operations, Backup & Monitoring

| ID | Status | Isi / hasil |
|---|---|---|
| OPS-001 | DONE | Unified health/heartbeat model tersedia. |
| OPS-002 | DONE | Alert severity INFO/WARNING/CRITICAL + dedupe tersedia. |
| OPS-003 | DONE | Incident open/ack/resolved + audit tersedia. |
| OPS-004 | DONE | PostgreSQL backup command, checksum/manifest, retention baseline, dan identity guard tersedia. |
| OPS-005 | PLAN | Off-server backup abstraction ada; provider cloud/Drive nyata belum final. |
| OPS-006 | DONE | Restore drill isolated tersedia dan fail-closed untuk backup/migration bermasalah. |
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
| PUB-006 | DONE | Rental dijelaskan sebagai Offer. |
| PUB-007 | DONE | Beli Source dijelaskan sebagai opsi ownership tanpa mengarang license terms. |
| PUB-008 | DONE | Demo mode memakai data synthetic dan tidak menyentuh DB/Telegram/payment nyata. |
| PUB-009 | DONE | Public docs tersedia. |
| PUB-010 | DONE | FAQ tersedia. |
| PUB-011 | DONE | Privacy, terms, refund policy, dan contact baseline tersedia. |
| PUB-012 | DONE | Responsive/mobile QA baseline selesai. |

---

## F. Commerce Core & Customer Portal

| ID | Status | Isi / hasil |
|---|---|---|
| COM-001 | DONE | Customer domain terpisah dari Payment Bot `users`; Telegram user ID menjadi identity stabil. |
| COM-002 | DONE | Product CRUD/lifecycle tersedia. |
| COM-003 | DONE | ProductPlan CRUD/sort/lifecycle tersedia. |
| COM-004 | DONE | Capability registry + plan assignment tersedia. |
| COM-005 | DONE | ProductOffer Rental / Source tersedia dengan server-side price. |
| COM-006 | DONE | Commerce Order/OrderItem terpisah dari Payment Bot transaction; quote snapshot immutable dan idempotent. |
| COM-007 | DONE | Provider-neutral CommercePayment abstraction tersedia. |
| COM-008 | PARKIR | Payment gateway adapter/provider acceptance diparkir OWNER. Existing KlikQRIS/DOKU code/evidence tidak dihapus dan tidak dilanjutkan. |
| COM-009 | PARKIR | Provider webhook acceptance/real callback→canonical PAID diparkir OWNER. Existing verification/idempotency code dipertahankan. |
| COM-010 | PARKIR | Real-provider public checkout/E2E diparkir OWNER. Provider-neutral checkout foundation yang sudah ada tetap dipertahankan. |
| COM-011 | DONE | Source-code purchase/delivery entitlement foundation tersedia: owned entitlement, release metadata, gated download boundary, relational safety. |
| COM-012 | DONE | Rental subscription/entitlement foundation tersedia: duration snapshot, paid-time start/expiry, owned rental read, concurrency safety. |
| COM-013 | DONE | Customer Telegram login request/challenge tersedia. |
| COM-014 | DONE | Customer session HttpOnly/SameSite melalui verified exchange tersedia. |
| COM-015 | DONE | `/app` menjadi dashboard customer: identitas Telegram aman, jumlah order/payment, ringkasan source/rental bila API tersedia, recent orders/payments, navigasi, serta empty state. |
| COM-016 | DONE | Order/payment history customer memiliki list dan detail yang mudah dibaca; order memakai snapshot historis, payment memakai field customer-safe, hubungan order↔payment dapat dinavigasi, dan ownership tetap ditegakkan backend. |
| COM-017 | PLAN | Purchase/download UI/boundary ada sebagian; sanitized artifact storage/delivery final belum diputuskan. |
| COM-018 | PLAN | Rental/subscription view ada sebagian; pengalaman customer final belum ditutup. |
| COM-019 | PLAN | Customer support di portal belum selesai. |
| COM-020 | PLAN | Refund/cancel/expire lifecycle commerce belum final. |

### Payment Gateway — keputusan OWNER

Seluruh pekerjaan Payment Gateway adalah **PARKIR** sampai OWNER membukanya lagi. Ini termasuk KlikQRIS, DOKU, provider credentials, real provider E2E, dan live webhook/provider acceptance. Jangan menghapus source/evidence yang sudah ada dan jangan menjadikan item gateway sebagai next task otomatis.

### Batas Customer Portal Phase 1

COM-015/016 hanya read/customer experience. Task ini tidak menambah payment mutation, provider retry, gateway selector, manual mark-paid, atau perubahan schema. Data customer lain tetap tidak boleh terlihat melalui endpoint customer-owned.

---

## G. Rental Platform

Target jangka panjang:

`Customer → Order → Payment → RentalEntitlement/Subscription → BotInstance → Runtime`

| ID | Status | Isi / hasil |
|---|---|---|
| RENT-001 | DONE | BotDefinition/release metadata foundation tersedia. |
| RENT-002 | DONE | BotInstance control-plane metadata tersedia; OWNER mutation / ADMIN read. |
| RENT-002A | DONE | RentalEntitlement dapat dihubungkan canonical ke maksimal satu BotInstance dengan constraint/concurrency safety. |
| RENT-003 | PARKIR | Version/release tracking lanjutan untuk upgrade safety. |
| RENT-004 | PARKIR | Isolated instance provisioning. |
| RENT-005 | PARKIR | Secure bot-token intake. |
| RENT-006 | PARKIR | Customer-safe configuration UI berdasarkan capability/schema. |
| RENT-007 | PARKIR | Runtime start/stop/status yang guarded. |
| RENT-008 | PARKIR | Subscription expiry/suspension lifecycle runtime. |
| RENT-009 | PARKIR | Fleet health integration ke monitoring. |
| RENT-010 | PARKIR | Produk rental pertama berbasis Payment Bot. |

**Arah OWNER 2026-10-09:** Rental direncanakan berjalan pada VPS/infrastruktur OWNER, dengan maintenance terjaga melalui WEB. Model **satu bot multi-tenant untuk banyak customer versus instance terpisah** belum diputuskan; evaluasi isolasi data/token, kapasitas, resource limit, biaya, dan update/maintenance setelah produk siap. Contoh paket Starter/Pro/Ultimate, harga, capability, dan durasi **belum final**. Customer tidak mendapat akses shell/server. Semua lanjutan RENT-003–010 tetap PARKIR.

---

## H. Source Code Sales

Target jangka panjang:

`Customer → Order → Payment → Purchase → License/Delivery Entitlement → Versioned Download`

| ID | Status | Isi / hasil |
|---|---|---|
| Foundation COM-011 | DONE | Hak purchase/delivery dasar sudah tersedia di Commerce. |
| SRC-001 | PARKIR | Proses membuat sanitized source artifact. |
| SRC-002 | PARKIR | Release/version metadata yang auditable. |
| SRC-003 | PARKIR | Final Source Purchase flow di atas foundation commerce. |
| SRC-004 | PARKIR | License model/terms. |
| SRC-005 | PARKIR | Controlled download final. |
| SRC-006 | PARKIR | Re-download policy. |
| SRC-007 | PARKIR | Support/update entitlement. |
| SRC-008 | PARKIR | Artifact checksum/integrity. |

Source yang dijual tidak boleh berupa checkout langsung dari development repository dan tidak boleh membawa `.env`, token, internal URL, atau private docs.

**Arah OWNER 2026-10-09:** Produk source nanti berupa **ZIP release yang sudah diaudit/disanitasi** beserta panduan instalasi jelas (PDF/Markdown/HTML atau format sesuai kebutuhan), bukan ZIP langsung dari development repo. Tier contoh Starter/Pro/Ultimate, produk nyata, harga, lisensi, hak update, versi, checksum, dan download ulang masih menunggu keputusan. SRC-001–008 tetap PARKIR.

---

## I. MEDIA / MENFESS / AUTOPOST — Menunggu PRD OWNER

OWNER belum memberikan PRD MEDIA, MENFESS, atau AUTOPOST ke repo WEB.

Karena itu ketiganya saat ini hanya **PLAN — menunggu PRD OWNER**. WEB tidak boleh:
- mengarang requirement dari asumsi;
- membaca sibling repo lalu menjadikannya task WEB otomatis;
- memecah area ini menjadi feature/task ID baru;
- mengaktifkan historical placeholder sebagai task.

| Area | Status | Arah |
|---|---|---|
| MEDIA → WEB | PLAN | Menunggu PRD MEDIA resmi dari OWNER. |
| MENFESS → WEB | PLAN | Menunggu PRD MENFESS resmi dari OWNER. |
| AUTOPOST → WEB | PLAN | Menunggu PRD AUTOPOST resmi dari OWNER. |

Setelah PRD resmi diberikan, requirement WEB ditambahkan sebagai task baru per scope melalui `docs/CURRENT_TASK.md` + Notion. Task tidak dibuat dari daftar historis di bawah.

### Historical pre-PRD placeholders — reference only

Placeholder MEDIA lama yang pernah tercatat: audit readiness, PRD khusus Media, deep-link, force subscribe, channel management, media/category CRUD, staged upload, auto-post, caption/default caption, broadcast, auto-delete, activity/statistics, dan MEDIA→WEB integration.

Placeholder MENFESS lama yang pernah tercatat: dedicated PRD, submission lifecycle, moderation, anti-spam/rate limit, privacy/anonymity, token/credit/payment model, delivery/channel behavior, admin controls, analytics, dan MENFESS→WEB integration.

Placeholder tersebut dipertahankan sebagai history dokumentasi, **bukan approved PRD, bukan active task, dan bukan future task list yang boleh dieksekusi otomatis**.

AUTOPOST belum memiliki historical feature breakdown di Master PRD dan tetap PLAN sampai PRD OWNER diberikan.

---

# 4. ROADMAP OWNER YANG SEDERHANA

Roadmap bukan task aktif otomatis.

1. Fondasi WEB / Payment Web / Auth / Public / Monitoring — mayoritas `DONE`.
2. Customer Portal — `PLAN` untuk COM-017 s.d. COM-020; COM-015/016 sudah `DONE`.
3. Off-server Backup/Ops — `PLAN`.
4. Payment Gateway Commerce — `PARKIR`.
5. Rental Platform continuation — `PARKIR`.
6. Source Code Sales continuation — `PARKIR`.
7. MEDIA → WEB — `PLAN`, menunggu PRD OWNER.
8. MENFESS → WEB — `PLAN`, menunggu PRD OWNER.
9. AUTOPOST → WEB — `PLAN`, menunggu PRD OWNER.
10. Production deploy/migration — `PARKIR` sampai OWNER memberi izin eksplisit.

---

# 5. KEPUTUSAN PRODUK YANG SUDAH DIKUNCI

- Platform terdiri dari PUBLIC + CUSTOMER + ADMIN/OWNER + shared platform core.
- Runtime Telegram tidak dipaksa diganti oleh Web.
- Telegram mutation dari Web memakai audited queue/outbox/worker bila relevan.
- Public browsing/demo guest-first.
- Customer identity utama Telegram passwordless dengan `telegram_user_id` authoritative.
- Owner/admin auth terpisah dari customer auth.
- Model commerce: Product → Plan → Capability → Offer.
- Rental dan Beli Source adalah Offer, bukan Product berbeda.
- Commerce Order/Payment terpisah dari Payment Bot VIP transaction.
- Metode pembayaran checkout WEB memakai satu pengaturan global yang dikendalikan OWNER; toggle QRIS/DANA manual sudah diimplementasikan pada source WEB dan tetap terpisah dari setting pembayaran Telegram Bot. Belum dideploy.
- QRIS/DANA manual tetap cadangan PG bila OWNER mengaktifkan; Payment Gateway nyata tetap PARKIR.
- Rental menghasilkan entitlement/subscription + BotInstance.
- Source purchase menghasilkan purchase + license/delivery entitlement.
- Model multi-tenant bersama versus BotInstance per customer untuk rental belum final; pemisahan data customer dan keamanan runtime tetap wajib.
- Monitor Bot V1 read/ack, bukan unrestricted remote shell/destructive control.
- Integrasi MEDIA/MENFESS/AUTOPOST tidak dimulai dari asumsi; ketiganya menunggu PRD resmi OWNER.
- WEB tumbuh menjadi pusat multi-project bertahap. Integrasi OPS atau bot lain menunggu scope/PRD WEB dari OWNER dan tidak memberi izin menyentuh repo/runtime mereka.
- Secret/production data tidak boleh masuk repo/docs/shareable artifact.
- Payment Gateway diparkir sampai OWNER eksplisit membukanya kembali.

---

# 6. KEPUTUSAN YANG MASIH TERBUKA

## Product / Commercial

- nama plan final;
- capability setiap plan;
- pricing yang belum dikunci;
- durasi rental;
- support/update source;
- license terms source;
- produk mana yang rental/source/keduanya.

## Commerce

- Dashboard pengaturan metode pembayaran WEB global: **VIR-WEB-010 DONE (source)** — toggle QRIS/DANA global OWNER, default OFF, pengamanan re-auth/audit dan server-side enforcement; pengujian lokal dan PostgreSQL terisolasi dilaporkan PASS, browser QA NOT RUN; belum deploy, PG tetap PARKIR;
- provider production final — **diskusi boleh, implementasi tetap PARKIR**;
- rekening/e-wallet manual tambahan selain QRIS/DANA belum final;
- refund/cancellation policy;
- invoice/receipt/tax requirement jika diperlukan.

## Rental

- customer-configurable fields;
- UX onboarding bot token;
- runtime isolation/database model final;
- grace period/cancellation;
- upgrade/downgrade;
- backup policy data customer bot;
- pilihan tenancy rental dan mekanisme maintenance WEB setelah produk/rencana kapasitas VPS final.

## Identitas OWNER / notifikasi / backup

- Arah OWNER: notifikasi transaksi, gangguan, maintenance, keamanan, serta hasil/gagal backup dikirim ke **email OWNER yang telah diverifikasi** atau alamat tujuan yang didaftarkan OWNER. Identitas pemilik diverifikasi sebelum hak OWNER/akses sensitif diaktifkan; email pribadi tidak di-hardcode dalam repo/dokumen publik.
- Off-server backup OPS-005 memakai storage terpisah dan akses terjaga. **Email untuk notifikasi/status backup**, bukan mengirim database dump/secret sebagai lampiran tanpa proteksi. Provider email/storage, retention, dan restore procedure final menunggu keputusan.
- Provider email nyata/rollout production tetap memerlukan izin dan validasi tersendiri.

## Public / Brand

- final copy/brand assets bila ingin direvisi;
- support/contact channel final;
- UI/UX WEB existing dipertahankan sementara. Bila ada task desain, GPT Chat boleh riset referensi UX untuk dimasukkan ke `docs/design/DESIGN.md` setelah disepakati. Agent tidak otomatis redesign atau menyalin UI referensi.

## Bot berikutnya

- MEDIA: menunggu PRD OWNER;
- MENFESS: menunggu PRD OWNER;
- AUTOPOST: menunggu PRD OWNER;
- setelah PRD diberikan, buat task WEB baru per scope; jangan mengaktifkan placeholder historis otomatis.

---

# 7. BATAS PRODUK & KEAMANAN

- GitHub `main` bukan bukti production sudah terdeploy.
- `DONE` pada task development tidak otomatis berarti production verified.
- Production/VPS/live provider memerlukan izin OWNER sesuai aturan repo.
- Secret tidak boleh disimpan plaintext di PRD, repo, issue, test fixture, atau report.
- Customer tidak boleh melihat data customer lain atau secret internal.
- Tidak ada manual `Mark Paid` publik untuk menggantikan provider verification.
- Jangan membuat task secara liar hanya karena item ada di roadmap. Saat OWNER meminta **lanjut WEB**, GPT Chat/orchestrator boleh memilih existing canonical PLAN scope yang paling ready dan membuat `VIR-WEB-###`; ID product/domain baru tetap OWNER-only.

---

# 8. CARA UPDATE DOKUMEN INI

Update PRD hanya ketika:

- OWNER mengubah arah produk;
- scope task berubah;
- task selesai dan hasil implementasinya perlu dicatat;
- keputusan produk dibuka/dikunci;
- batas produk/security berubah.

Jangan menaruh riwayat test/commit panjang di PRD. Bukti teknis detail tetap di Git history, test suite, CI, CHANGELOG, atau audit docs.

**Pemakaian harian:** Master Checklist → Current Task → PRD bila ingin melihat detail seluruh task.
