# VIRALINMAS MASTER CHECKLIST — OWNER VIEW

**Fungsi:** ringkasan cepat seluruh area project WEB.

Detail setiap **item/domain WEB** ada di `VIRALINMAS_MASTER_PRD.md`. Task eksekusi aktif memakai ID `VIR-WEB-###` dan hanya dilacak di Notion `Tugas` + `docs/CURRENT_TASK.md`.

> **PRESERVATION RULE — OWNER (PATEN):** Master Checklist adalah dokumentasi historis **item/domain WEB yang sudah ada** (`PAY-*`, `COM-*`, `AUTH-*`, `OPS-*`, dll), bukan ledger ID task eksekusi. Jangan menghapus, menggabungkan rentang ID, mengganti nomor, atau menimpa item lama hanya untuk merapikan dokumen. Task eksekusi `VIR-WEB-###` **tidak ditambahkan sebagai ID/baris baru di Master Checklist**. Jika sebuah task mengubah scope yang sudah ada, cukup update status/ringkasan item Master Checklist yang relevan berdasarkan evidence. ID Master Checklist baru hanya dibuat bila OWNER secara eksplisit mendefinisikan scope produk/domain baru. Area yang belum memiliki PRD OWNER tidak boleh dipecah menjadi item/fitur spekulatif. Saat OWNER berkata **“lanjut WEB”**, GPT Chat/orchestrator boleh memilih existing `PLAN` item yang paling ready dan membentuk task `VIR-WEB-###`; ini tidak memberi izin membuat ID domain baru.

## Status yang dipakai

Hanya tiga status:

- `DONE` — scope task sudah selesai sesuai batas yang dicatat.
- `PLAN` — akan dikerjakan atau masih ada bagian yang belum selesai.
- `PARKIR` — owner sengaja menunda; jangan dikerjakan sampai owner membukanya lagi.

Catatan seperti production, staging, automated test, merged, atau unverified bukan status OWNER.

---

# 1. Ringkasan Portfolio

| Area | Status | Ringkasan |
|---|---|---|
| WEB / Platform Core | DONE | Fondasi FastAPI, Next.js, PostgreSQL/Alembic, audit, security baseline, dan struktur platform sudah ada. |
| Payment Bot → Web Control | DONE | Operasi owner utama Payment Bot sudah memiliki Web parity sesuai scope yang diselesaikan. |
| Auth & Security | DONE | Owner/admin auth, permission, re-auth aksi sensitif, rate limit, dan customer Telegram passwordless sudah ada. |
| Website Publik / Storefront | DONE | Home, katalog, product detail, pricing, demo, docs, FAQ, legal, dan responsive baseline sudah ada. |
| Monitoring / Monitor Bot | DONE | Health, alert, incident, queue, backup read, dan Monitor Bot read/ack baseline sudah ada. |
| Backup Off-server | PLAN | Backup/restore lokal ada; provider off-server/cloud nyata masih perlu dilanjutkan. |
| Commerce Core | DONE | Customer, Product, Plan, Capability, Offer, Order, payment abstraction, serta manual payment QRIS/DANA dengan review OWNER sudah ada. |
| Payment Gateway Commerce | PARKIR | Seluruh pekerjaan gateway/provider diparkir oleh OWNER. Code/evidence yang sudah ada tetap dipertahankan. |
| Customer Portal | PLAN | Dashboard, order/payment history, dan manual payment QRIS/DANA sudah selesai; purchase/download final, rental final, support, dan lifecycle masih tersisa. |
| Rental Platform | PARKIR | Fondasi entitlement, BotDefinition, BotInstance, dan identity link sudah ada; model multi-tenant vs per-instance serta tier final menunggu keputusan OWNER. |
| Source Code Sales | PARKIR | Fondasi purchase/delivery entitlement sudah ada; arah ZIP release bersih plus panduan instalasi, tetapi produk/tier final belum siap. |
| MEDIA → WEB | PLAN | Menunggu PRD MEDIA dari OWNER. WEB tidak membuat task/fitur detail sebelum PRD diberikan. |
| MENFESS → WEB | PLAN | Menunggu PRD MENFESS dari OWNER. WEB tidak membuat task/fitur detail sebelum PRD diberikan. |
| AUTOPOST → WEB | PLAN | Menunggu PRD AUTOPOST dari OWNER. WEB tidak membuat task/fitur detail sebelum PRD diberikan. |
| Production Deploy/Migration | PARKIR | Git/main bukan deployment. Production hanya dilakukan setelah izin owner eksplisit. |

---

# 2. Status per Domain

## A. Tata kelola & repository

### Tata kelola & dokumentasi

| ID | Status | Ringkasan |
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

### Peran repository

| ID | Status | Ringkasan |
|---|---|---|
| REP-001 | DONE | `payment-bot` ditetapkan sebagai repo Payment Bot canonical. |
| REP-002 | DONE | Legacy Payment snapshot dipertahankan sebagai history/reference. |
| REP-003 | DONE | `viralinmas-web` ditetapkan sebagai platform/control-plane aktif. |
| REP-004 | DONE | Setiap repo memiliki Git history sendiri. |
| REP-005 | PLAN | Normalisasi remote/ownership/naming GitHub belum menjadi prioritas final. |
| REP-006 | DONE | Standard local workspace/repo naming ditetapkan. |

## B. Payment Bot → Web

| ID | Status | Ringkasan |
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
| Production verification Payment Web | PARKIR | Production verification/deploy Payment Web menunggu izin OWNER eksplisit. |

## C. Auth & Security

| ID | Status | Ringkasan |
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
| Live email / production rollout | PARKIR | Validasi provider email sungguhan dan rollout production menunggu fase production. |

## D. Operations & Monitoring

### Operations

| ID | Status | Ringkasan |
|---|---|---|
| OPS-001 | DONE | Unified health/heartbeat model tersedia. |
| OPS-002 | DONE | Alert severity INFO/WARNING/CRITICAL + dedupe tersedia. |
| OPS-003 | DONE | Incident open/ack/resolved + audit tersedia. |
| OPS-004 | DONE | PostgreSQL backup command, checksum/manifest, retention baseline, dan identity guard tersedia. |
| OPS-005 | PLAN | Off-server backup abstraction ada; provider nyata belum final. Arah OWNER: laporan/status backup ke email OWNER terverifikasi; dump sensitif tidak dikirim bebas sebagai lampiran. |
| OPS-006 | DONE | Restore drill isolated tersedia dan fail-closed untuk backup/migration bermasalah. |
| OPS-007 | DONE | Queue/dead-letter health summary/SOP tersedia. |
| OPS-008 | DONE | Disk/memory/process monitoring tersedia. |
| OPS-009 | DONE | TLS/domain expiry monitoring tersedia. |
| OPS-010 | DONE | Release/version/database-revision monitoring tersedia. |

### Monitor Bot

| ID | Status | Ringkasan |
|---|---|---|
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

## E. Website Publik

| ID | Status | Ringkasan |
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

## F. Commerce & Customer Portal

| ID | Status | Ringkasan |
|---|---|---|
| COM-001 | DONE | Customer domain terpisah dari Payment Bot `users`; Telegram user ID menjadi identity stabil. |
| COM-002 | DONE | Product CRUD/lifecycle tersedia. |
| COM-003 | DONE | ProductPlan CRUD/sort/lifecycle tersedia. |
| COM-004 | DONE | Capability registry + plan assignment tersedia. |
| COM-005 | DONE | ProductOffer Rental / Source tersedia dengan server-side price. |
| COM-006 | DONE | Commerce Order/OrderItem terpisah dari Payment Bot transaction; quote snapshot immutable dan idempotent. |
| COM-007 | DONE | Provider-neutral CommercePayment abstraction tersedia; manual QRIS/DANA dengan instruksi, upload bukti privat, review OWNER approve/reject, canonical `PAID`/entitlement, serta guard idempotency/concurrency sudah tersedia. |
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

> **Keputusan OWNER 2026-10-09 (implementation task VIR-WEB-010 BLOCKED menunggu test runner; belum menjadi fitur DONE):** Semua checkout WEB memakai **satu pengaturan pembayaran global**; OWNER nantinya bisa ON/OFF metode QRIS/DANA manual dan PG dari dashboard, tanpa pemisahan per produk. Pengaturan pembayaran di masing-masing Telegram Bot tetap mandiri. Toggle dashboard kandidat sudah ditulis tetapi **VIR-WEB-010 BLOCKED** karena tests NOT RUN (belum DONE/deploy) dan PG **tetap PARKIR**; detail di Master PRD.

## G. Rental

| ID | Status | Ringkasan |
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

## H. Source Code Sales

| ID | Status | Ringkasan |
|---|---|---|
| Commerce entitlement foundation | DONE | Hak purchase/delivery dasar sudah tersedia melalui COM-011. |
| SRC-001 | PARKIR | Proses membuat sanitized source artifact. |
| SRC-002 | PARKIR | Release/version metadata yang auditable. |
| SRC-003 | PARKIR | Final Source Purchase flow di atas foundation commerce. |
| SRC-004 | PARKIR | License model/terms. |
| SRC-005 | PARKIR | Controlled download final. |
| SRC-006 | PARKIR | Re-download policy. |
| SRC-007 | PARKIR | Support/update entitlement. |
| SRC-008 | PARKIR | Artifact checksum/integrity. |

## I. Bot Lain yang Belum Punya PRD WEB

> **Rule:** MEDIA, MENFESS, dan AUTOPOST belum memiliki PRD yang diberikan OWNER ke repo WEB. Karena itu statusnya hanya **PLAN — menunggu PRD OWNER**. Jangan membuat task ID, feature breakdown, acceptance, atau integrasi detail dari asumsi/source repo lain.

| Area | Status | Ringkasan |
|---|---|---|
| MEDIA → WEB | PLAN | Menunggu PRD MEDIA dari OWNER. |
| MENFESS → WEB | PLAN | Menunggu PRD MENFESS dari OWNER. |
| AUTOPOST → WEB | PLAN | Menunggu PRD AUTOPOST dari OWNER. |

### Historical placeholder — dipertahankan, bukan task aktif

Daftar di bawah adalah placeholder lama sebelum aturan PRD dipatenkan. **Jangan dieksekusi dan jangan dipakai sebagai sumber pembuatan task baru.** Saat OWNER memberikan PRD resmi, task baru ditambahkan dengan ID baru sesuai scope; placeholder lama tetap disimpan sebagai history.

#### MEDIA historical placeholders

- MEDIA-001 — Audit readiness Media.
- MEDIA-002 — PRD khusus Media.
- MEDIA-003 — Deep-link media.
- MEDIA-004 — Force subscribe.
- MEDIA-005 — Channel management public/private.
- MEDIA-006 — Media/category CRUD.
- MEDIA-007 — Staged upload.
- MEDIA-008 — Auto-post scheduler.
- MEDIA-009 — Caption/default caption management.
- MEDIA-010 — Broadcast.
- MEDIA-011 — Auto-delete scheduler.
- MEDIA-012 — Activity log/statistics.
- MEDIA-013 — MEDIA → WEB integration.

#### MENFESS historical placeholders

- MEN-001 — Dedicated Menfess PRD.
- MEN-002 — Submission lifecycle.
- MEN-003 — Moderation.
- MEN-004 — Anti-spam/rate limit.
- MEN-005 — Privacy/anonymity policy.
- MEN-006 — Token/credit/payment model.
- MEN-007 — Delivery/channel behavior.
- MEN-008 — Admin controls.
- MEN-009 — Analytics.

AUTOPOST belum memiliki placeholder task historis di Master Checklist. Jangan membuat breakdown sampai PRD OWNER tersedia.

---


# 3. Prioritas yang Terlihat Saat Ini

Ini ringkasan portfolio, bukan izin Work/Kilo mengeksekusi sendiri. Item PARKIR tetap membutuhkan OWNER untuk dibuka. Existing PLAN boleh dipilih GPT Chat/orchestrator menjadi `VIR-WEB-###` ketika OWNER meminta **lanjut WEB**, berdasarkan dependency/readiness dan tanpa membuat ID domain baru:

1. Customer Portal yang masih tersisa: COM-017 s.d. COM-020.
2. Off-server backup/ops: OPS-005.
3. Payment Gateway tetap PARKIR sampai OWNER membukanya kembali.
4. Rental / Source tetap PARKIR sampai OWNER membuka salah satunya.
5. MEDIA/MENFESS/AUTOPOST tetap PLAN dan hanya menunggu PRD resmi dari OWNER; jangan dibuat task detail sebelum PRD diberikan.

---

# 4. Tempat Membaca Detail

- Seluruh detail task dan apa yang sudah dibangun: `VIRALINMAS_MASTER_PRD.md`
- Task yang sedang aktif: `docs/CURRENT_TASK.md`
- Cara setup PC/dev: `docs/OWNER_HANDBOOK.md`
- Cara OWNER membaca docs: `docs/OWNER_HANDBOOK.md`
- Bukti teknis/history: Git history, CHANGELOG, tests, audit docs.


---

# 5. Aturan Pemeliharaan Master Checklist — PATEN

1. Master Checklist memakai **ID domain WEB yang sudah ada** seperti `PAY-*`, `COM-*`, `AUTH-*`, `OPS-*`, `PUB-*`, `RENT-*`, dan `SRC-*`.
2. Task eksekusi `VIR-WEB-###` adalah layer berbeda dan hanya dilacak di Notion `Tugas` + `docs/CURRENT_TASK.md`; **jangan salin ID VIR-WEB menjadi baris baru di Master Checklist**.
3. Bila task `VIR-WEB-###` menyelesaikan/mengubah scope yang sudah ada, update status/ringkasan **ID Master Checklist yang relevan** saja.
4. **Dilarang membuat ID Master Checklist baru secara otomatis.** ID baru hanya dibuat jika OWNER secara eksplisit mendefinisikan scope produk/domain baru.
5. **Dilarang menggabungkan item lama** menjadi rentang seperti `PAY-001 s.d. PAY-023` sebagai pengganti daftar individual.
6. **Dilarang menghapus, renumber, atau menimpa item lama** hanya untuk merapikan dokumen. Item `DONE` tetap disimpan.
7. Status `PLAN` di Master Checklist adalah backlog/arah produk WEB yang belum selesai; **bukan active task** dan tidak boleh dieksekusi tanpa task `VIR-WEB-###` dari OWNER.
8. Jika perlu reorganisasi, pindahkan detail lama ke archive/history dengan referensi jelas; jangan hilangkan informasinya.
9. MEDIA, MENFESS, AUTOPOST/POSTX, atau bot baru lain tanpa PRD OWNER tetap `PLAN — menunggu PRD OWNER`; jangan membuat breakdown dari asumsi/source repo lain.
10. Perubahan aturan ini memerlukan instruksi OWNER eksplisit.
