# VIRALINMAS MASTER CHECKLIST — OWNER VIEW

**Fungsi:** ringkasan cepat seluruh area project WEB.

Dokumen ini sengaja dibuat sederhana. Detail setiap task ada di `VIRALINMAS_MASTER_PRD.md`. Detail task yang sedang aktif ada di `docs/CURRENT_TASK.md`.

## Status yang dipakai

Hanya tiga status:

- `DONE` — scope task sudah selesai sesuai batas yang dicatat.
- `PLAN` — akan dikerjakan, sedang dikerjakan, atau menunggu dependency/blocker.
- `PARKIR` — owner sengaja menunda dan task tidak boleh dilanjutkan sampai dibuka kembali.

Catatan seperti `production belum`, `staging`, `automated test`, `merged`, atau `unverified` bukan status. Itu ditulis di PRD/CURRENT_TASK bila perlu.

---

# 1. Ringkasan Portfolio

| Area | Status | Ringkasan |
|---|---|---|
| WEB / Platform Core | DONE | Fondasi FastAPI, Next.js, PostgreSQL/Alembic, audit, security baseline, dan struktur platform sudah ada. |
| Payment Bot → Web Control | DONE | Operasi owner utama Payment Bot sudah punya Web parity sesuai scope yang diselesaikan. |
| Auth & Security | DONE | Owner/admin auth, permission, re-auth aksi sensitif, rate limit, dan customer Telegram passwordless sudah diimplementasikan sesuai scope code/test. |
| Website Publik / Storefront | DONE | Home, katalog, product detail, pricing, demo, docs, FAQ, legal, dan responsive baseline sudah ada. |
| Monitoring / Monitor Bot | DONE | Health, alert, incident, queue, backup read, dan Monitor Bot read/ack baseline sudah ada. |
| Backup Off-server | PLAN | Backup/restore lokal ada; provider off-server/cloud nyata masih perlu dilanjutkan. |
| Commerce Core | DONE | Customer, Product, Plan, Capability, Offer, Order, dan payment abstraction sudah ada. |
| Payment Gateway Commerce | PLAN | Adapter/webhook/checkout sudah banyak teruji; real provider acceptance masih belum ditutup. |
| Customer Portal | PLAN | Login/session, shell, order/payment/purchase/rental read sudah sebagian ada; portal belum selesai penuh. |
| Rental Platform | PARKIR | Fondasi entitlement, BotDefinition, BotInstance, dan identity link sudah ada; provisioning/runtime continuation ditunda owner. |
| Source Code Sales | PARKIR | Fondasi purchase/delivery entitlement sudah ada; artifact/license/download final continuation ditunda owner. |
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
| Production verification Payment Web | PARKIR | Tidak dianggap selesai hanya karena local/staging/code sudah lulus. Production menunggu izin owner. |

## C. Auth & Security

| Area | Status | Ringkasan |
|---|---|---|
| AUTH-001 s.d. AUTH-011 | DONE | DEV owner auth, production-owner auth contract, email verification, admin invitation/activation, granular permission, login throttle, fresh re-auth, dan customer Telegram identity sudah selesai pada level code/test. |
| Live email / production rollout | PARKIR | Validasi provider email sungguhan dan rollout flag production menunggu fase production yang diizinkan owner. |

## D. Operations & Monitoring

| Area | Status | Ringkasan |
|---|---|---|
| OPS-001 s.d. OPS-004 | DONE | Health, alert, incident, dan backup PostgreSQL baseline ada. |
| OPS-005 | PLAN | Off-server/cloud backup nyata belum selesai. |
| OPS-006 s.d. OPS-010 | DONE | Restore drill, queue health, system monitoring, TLS/domain expiry, release/version monitoring sudah ada. |
| MON-001 s.d. MON-009 | DONE | Monitor Bot V1 read/ack baseline selesai. |
| MON-010 | PARKIR | Remote destructive controls bukan target V1 dan tidak dikerjakan sekarang. |

## E. Website Publik

| Area | Status | Ringkasan |
|---|---|---|
| PUB-001 s.d. PUB-012 | DONE | Struktur publik, brand, katalog, Payment Bot product page, pricing, rental/source presentation, demo, docs, FAQ, legal, dan responsive QA sudah ada. |

## F. Commerce & Customer Portal

| Area | Status | Ringkasan |
|---|---|---|
| COM-001 s.d. COM-007 | DONE | Customer domain, product/plan/capability/offer, order, dan payment abstraction selesai. |
| COM-008 s.d. COM-010 | PLAN | Payment gateway, verified webhook, dan public checkout belum ditutup dengan real provider E2E. |
| COM-011 | DONE | Source purchase/delivery entitlement foundation selesai sesuai scope lokal. |
| COM-012 | DONE | Rental subscription/entitlement foundation selesai sesuai scope lokal. |
| COM-013 | DONE | Customer Telegram login request tersedia. |
| COM-014 | DONE | Customer session contract tersedia; production rollout bukan bagian status ini. |
| COM-015 s.d. COM-020 | PLAN | Dashboard customer, history, download, rental view final, support, dan refund/cancel/expire masih perlu diselesaikan. |

## G. Rental

| Area | Status | Ringkasan |
|---|---|---|
| RENT-001, RENT-002, RENT-002A | DONE | BotDefinition/release metadata, BotInstance, dan link entitlement→instance sudah ada. |
| RENT-003 s.d. RENT-010 | PARKIR | Version tracking lanjutan, provisioning, token intake, config customer, runtime control, expiry, health integration, dan produk rental pertama ditunda owner. |

## H. Source Code Sales

| Area | Status | Ringkasan |
|---|---|---|
| Commerce entitlement foundation | DONE | Hak purchase/delivery dasar sudah ada melalui COM-011. |
| SRC-001 s.d. SRC-008 | PARKIR | Sanitized artifact, release metadata, license, controlled download, re-download, support/update entitlement, dan checksum ditunda owner. |

## I. Media dan Menfess

| Area | Status | Ringkasan |
|---|---|---|
| MEDIA repo/product readiness | PLAN | Dikerjakan di repo MEDIA, bukan task WEB ini. |
| MEDIA-013 / MEDIA → WEB | PARKIR | Integrasi Web menunggu Media siap dan owner membukanya. |
| MENFESS repo/product readiness | PLAN | Dikerjakan di repo MENFESS, bukan task WEB ini. |
| MENFESS → WEB | PARKIR | Integrasi Web menunggu Menfess siap dan owner membukanya. |

---

# 3. Prioritas yang Terlihat Saat Ini

Urutan ini hanya ringkasan portfolio, bukan izin otomatis untuk memulai task baru:

1. Tutup Payment Gateway Commerce saat blocker provider sudah jelas.
2. Selesaikan Customer Portal.
3. Selesaikan off-server backup/ops yang masih kurang.
4. Rental / Source tetap PARKIR sampai owner membuka salah satunya.
5. MEDIA/MENFESS integration tetap PARKIR sampai repo bot terkait siap.

Task baru tetap harus berasal dari instruksi owner atau task aktif yang sudah disetujui.

---

# 4. Tempat Membaca Detail

- Seluruh detail task dan apa yang sudah dibangun: `VIRALINMAS_MASTER_PRD.md`
- Task yang sedang aktif: `docs/CURRENT_TASK.md`
- Cara setup PC/dev: `docs/tools-owner/START_HERE.md`
- Cara OWNER membaca docs: `docs/OWNER_GUIDE.md`
- Bukti teknis/history: Git history, CHANGELOG, tests, audit docs.
