# VIRALINMAS MASTER CHECKLIST — OWNER VIEW

**Fungsi:** ringkasan cepat seluruh area project WEB.

Detail setiap task ada di `VIRALINMAS_MASTER_PRD.md`. Detail task yang sedang aktif ada di `docs/CURRENT_TASK.md`.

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
| Commerce Core | DONE | Customer, Product, Plan, Capability, Offer, Order, dan payment abstraction sudah ada. |
| Payment Gateway Commerce | PARKIR | Seluruh pekerjaan gateway/provider diparkir oleh OWNER. Code/evidence yang sudah ada tetap dipertahankan. |
| Customer Portal | PLAN | Dashboard serta order/payment history sudah selesai; purchase/download, rental final, support, dan lifecycle masih tersisa. |
| Rental Platform | PARKIR | Fondasi entitlement, BotDefinition, BotInstance, dan identity link sudah ada; kelanjutannya diparkir. |
| Source Code Sales | PARKIR | Fondasi purchase/delivery entitlement sudah ada; kelanjutannya diparkir. |
| MEDIA → WEB | PARKIR | Menunggu repo MEDIA mature dan keputusan owner membuka integrasi. |
| MENFESS → WEB | PARKIR | Menunggu repo MENFESS mature dan keputusan owner membuka integrasi. |
| Production Deploy/Migration | PARKIR | Git/main bukan deployment. Production hanya dilakukan setelah izin owner eksplisit. |

---

# 2. Status per Domain

## A. Tata kelola & repository

| ID/Area | Status | Ringkasan |
|---|---|---|
| GOV-001 s.d. GOV-006 | DONE | PRD/checklist/workflow/docs baseline tersedia dan history lama dipisahkan. |
| GOV-007 | PLAN | Artifact PRD/DOCX di Drive belum menjadi prioritas utama. |
| GOV-008 | DONE | Fresh-PC bootstrap owner sudah tersedia. |
| DEPLOY-001 | DONE | Contract environment/deploy sudah didokumentasikan; bukan berarti production sudah dideploy. |
| REP-001 s.d. REP-004, REP-006 | DONE | Peran repo dan local workspace sudah ditetapkan. |
| REP-005 | PLAN | Normalisasi remote/ownership repo belum menjadi pekerjaan final. |

## B. Payment Bot → Web

| Area | Status | Ringkasan |
|---|---|---|
| PAY-001 s.d. PAY-023 | DONE | User/transaction, approve-reject, recovery, package, membership, promo, manual sale/claim, support, rejoin, channel, broadcast, monitoring, audit, dan safety guard sudah memiliki Web parity sesuai scope. |
| Production verification Payment Web | PARKIR | Production menunggu izin owner. |

## C. Auth & Security

| Area | Status | Ringkasan |
|---|---|---|
| AUTH-001 s.d. AUTH-011 | DONE | DEV/production auth contract, email verification, admin invitation, permission, login throttle, fresh re-auth, dan customer Telegram identity sudah selesai pada level code/test. |
| Live email / production rollout | PARKIR | Validasi provider email sungguhan dan rollout production menunggu fase production. |

## D. Operations & Monitoring

| Area | Status | Ringkasan |
|---|---|---|
| OPS-001 s.d. OPS-004 | DONE | Health, alert, incident, dan backup PostgreSQL baseline ada. |
| OPS-005 | PLAN | Off-server/cloud backup nyata belum selesai. |
| OPS-006 s.d. OPS-010 | DONE | Restore drill, queue health, system monitoring, TLS/domain expiry, release/version monitoring sudah ada. |
| MON-001 s.d. MON-009 | DONE | Monitor Bot V1 read/ack baseline selesai. |
| MON-010 | PARKIR | Remote destructive controls bukan target V1. |

## E. Website Publik

| Area | Status | Ringkasan |
|---|---|---|
| PUB-001 s.d. PUB-012 | DONE | Struktur publik, brand, katalog, pricing, rental/source presentation, demo, docs, FAQ, legal, dan responsive QA sudah ada. |

## F. Commerce & Customer Portal

| Area | Status | Ringkasan |
|---|---|---|
| COM-001 s.d. COM-007 | DONE | Customer domain, product/plan/capability/offer, order, dan payment abstraction selesai. |
| COM-008 s.d. COM-010 | PARKIR | Payment gateway, provider webhook acceptance, dan real provider checkout/E2E diparkir oleh OWNER. |
| COM-011 | DONE | Source purchase/delivery entitlement foundation selesai sesuai scope. |
| COM-012 | DONE | Rental subscription/entitlement foundation selesai sesuai scope. |
| COM-013 | DONE | Customer Telegram login request tersedia. |
| COM-014 | DONE | Customer session contract tersedia. |
| COM-015 | DONE | `/app` menjadi dashboard customer dengan identitas aman, ringkasan, riwayat terbaru, dan empty state. |
| COM-016 | DONE | Order/payment history list-detail customer selesai dengan ownership backend dan tampilan customer-safe. |
| COM-017 s.d. COM-020 | PLAN | Purchase/download final, rental view final, customer support, dan refund/cancel/expire masih belum selesai. |

## G. Rental

| Area | Status | Ringkasan |
|---|---|---|
| RENT-001, RENT-002, RENT-002A | DONE | BotDefinition/release metadata, BotInstance, dan link entitlement→instance sudah ada. |
| RENT-003 s.d. RENT-010 | PARKIR | Version tracking, provisioning, token intake, config customer, runtime control, expiry, health integration, dan produk rental pertama diparkir. |

## H. Source Code Sales

| Area | Status | Ringkasan |
|---|---|---|
| Commerce entitlement foundation | DONE | Hak purchase/delivery dasar sudah ada melalui COM-011. |
| SRC-001 s.d. SRC-008 | PARKIR | Sanitized artifact, release metadata, license, controlled download, re-download, support/update entitlement, dan checksum diparkir. |

## I. Media dan Menfess

| Area | Status | Ringkasan |
|---|---|---|
| MEDIA repo/product readiness | PLAN | Status sumber MEDIA dibaca dari repo MEDIA; bukan task WEB otomatis. |
| MEDIA → WEB | PARKIR | Integrasi Web menunggu Media siap dan owner membukanya. |
| MENFESS repo/product readiness | PLAN | Status sumber MENFESS dibaca dari repo MENFESS; bukan task WEB otomatis. |
| MENFESS → WEB | PARKIR | Integrasi Web menunggu Menfess siap dan owner membukanya. |

---

# 3. Prioritas yang Terlihat Saat Ini

Ini hanya ringkasan portfolio, bukan izin otomatis membuat task baru:

1. Customer Portal yang masih tersisa: COM-017 s.d. COM-020.
2. Off-server backup/ops: OPS-005.
3. Payment Gateway tetap PARKIR sampai OWNER membukanya kembali.
4. Rental / Source tetap PARKIR sampai OWNER membuka salah satunya.
5. MEDIA/MENFESS integration tetap PARKIR sampai repo bot terkait siap.

---

# 4. Tempat Membaca Detail

- Seluruh detail task dan apa yang sudah dibangun: `VIRALINMAS_MASTER_PRD.md`
- Task yang sedang aktif: `docs/CURRENT_TASK.md`
- Cara setup PC/dev: `docs/tools-owner/START_HERE.md`
- Cara OWNER membaca docs: `docs/OWNER_GUIDE.md`
- Bukti teknis/history: Git history, CHANGELOG, tests, audit docs.
