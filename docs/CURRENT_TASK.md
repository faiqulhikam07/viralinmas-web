# WEB — TASK LEDGER

**Repo state:** VIR-WEB-011 PROSES — AUDIT/PLANNING ONLY  
**Updated:** 2026-10-13

Repo: faiqulhikam07/viralinmas-web

## Rule

- BELUM = task resmi, scope jelas, siap dikerjakan.
- PROSES = sedang dikerjakan executor.
- BLOCKED = ada blocker nyata yang mencegah completion/continuation.
- PARKIR = sengaja ditunda OWNER; jangan dikerjakan.
- DONE = implementation + required automated tests + affected docs/checklist + merge/push main selesai.
- Manual OWNER/browser/VPS staging validation tidak menahan source-complete implementation task dari DONE bila validation itu bukan acceptance task. Bila tujuan task memang staging/browser/pre-deploy QA, evidence tersebut tetap wajib sebelum DONE.
- Same-scope bug/finding membuka Task ID yang sama; requirement/flow baru memakai task baru.
- Task ID WEB memakai VIR-WEB-### dan harus sama di Notion + GitHub. Task wajib menyebut existing Master Checklist ID/domain yang disentuh bila applicable.
- “Selesaikan yang belum” = kerjakan semua task executable WEB satu per satu sesuai dependency; jangan melewati BLOCKED/decision gate diam-diam.

## PROSES

### VIR-WEB-011 — Refactor Baseline, Feature Freeze & Architecture Decision

**Status:** PROSES — audit/architecture planning only; implementation source NOT STARTED.  
**Scope:** WEB only (`faiqulhikam07/viralinmas-web`).  
**Product Area/Checklist:** lintas area existing (GOV/REP/AUTH/PAY/COM/OPS/dll sesuai source); **tidak membuat ID Master Checklist baru**. Existing DONE/PLAN/PARKIR tetap dipertahankan.  
**Owner decision:** 2026-10-13 — prioritaskan modernisasi bahasa/struktur source untuk project jangka panjang; **tidak menambah fitur** selama refactor foundation; fitur existing dipertahankan sampai ada proof obsolete. Domain/DNS ditunda.  
**Notion:** https://app.notion.com/p/3f70dbada16f8191b372f22739ec794b

#### Tujuan dan scope

1. Audit latest main + existing PRD, Master Checklist, current tests, frontend routes, backend API/services/models/migrations dan deployment contracts secara read-only.
2. Buat feature-parity inventory per existing ID; bedakan `DONE` source dengan live deployment dan `PLAN/PARKIR`. Pertahankan historis ID dan evidence.
3. Klasifikasikan **KEEP / REFACTOR(PORT) / REMOVE CANDIDATE / PARKIR**, dengan alasan, consumer/dependency, compatibility dan rollback. Tidak menghapus fitur atau migrasi lama selama audit.
4. Identifikasi technical debt: legacy PAYMENT/shared PostgreSQL assumptions, demo/seed/test code, oversized modules, model ownership, frontend layout/styles, runtime/worker separations.
5. Evaluasi arsitektur baru, bukan langsung memutuskan: Go core vs existing FastAPI, React/TypeScript Next.js vs Vite, PostgreSQL ownership/schema bersih dalam environment terisolasi, Python khusus integrasi bila diperlukan.
6. Tetapkan DEV-only fixture/test policy: username test konsisten dan password di ignored runtime/test config, tidak commit password default; seed fail-closed di production; fake/sanitized data, minimal manual QA, automation-first. Jangan meminta atau mengubah live credential.
7. Susun urutan implementation task kecil dengan acceptance + test contract dan human decision gates; integrasi bot lain baru setelah PRD/contract final.

#### Acceptance dan evidence

- Dokumen audit baseline mencantumkan exact `main` SHA, inventory source, existing feature/route/API/schema/test mapping dan klasifikasi dengan bukti serta gap yang masih harus diaudit.
- Architecture Decision Record/decision matrix berisi tradeoff, isolation/migration/rollback, termasuk item yang belum final.
- Scope lock: tidak ada fitur baru, tidak ada ID Product Area baru, tidak ada cross-repo changes, tidak ada production/deploy/runtime/DB/live mutation.
- Pengujian tiap tahap dicatat `PASS/FAIL/NOT RUN` sesuai eksekusi; audit dokumentasi bukan bukti unit test, E2E, migration atau runtime PASS.
- Notion ↔ task ledger tetap sinkron. Setelah acceptance terpenuhi dan dokumen diverifikasi, task baru dapat DONE; implementasi dimulai pada task berikutnya.

#### Progress audit (2026-10-13)

- GitHub `main` verified at `5f3e790d3c81e4fcfe5545fcfd52f61611eb3bff` sebelum penambahan task audit ini.
- Inventory awal: 665 file tracked; FastAPI/SQLAlchemy/Alembic + PostgreSQL; frontend Next.js 15/React 19/TypeScript; legacy Payment shared-DB contract di docs arsitektur; kandidat Go/React tertera pada roadmap.
- Existing nonproduction OWNER seed menggunakan `DEV_OWNER_USERNAME`/`DEV_OWNER_PASSWORD`, dengan fallback password bawaan yang harus dinilai/diamankan saat implementation; jangan pakai default tersebut pada instance internet-facing.
- Feature-by-feature parity mapping dan final technology decision: **IN PROGRESS / NOT YET VERIFIED**.
- Automated backend/frontend tests, browser QA, database migration, live checks: **NOT RUN** oleh GPT Chat pada task ini.
- Preliminary audit notes: `docs/audits/WEB_REFACTOR_BASELINE_2026-10-13.md` (akan diperbarui sesuai evidence).
- Checkpoint tambahan: `docs/audits/WEB_REFACTOR_FEATURE_MATRIX_2026-10-13.md` memetakan **120 existing individual Master Checklist ID** (93 DONE, 7 PLAN, 20 PARKIR) ke kandidat file source/test; **104 memiliki kandidat path dan 16 belum / governance**. Ini **mapping struktural berbasis filename, bukan feature-parity test maupun pengesahan penghapusan**. Per-ID route/function/DB consumer detail masih perlu diaudit.
- Architecture comparison: `docs/audits/WEB_REFACTOR_ADR_CANDIDATES_2026-10-13.md`; Go modular core + existing Next.js/React menjadi **rekomendasi sementara**, bukan keputusan final atau izin implementasi. Migrasi shared WEB↔PAYMENT database tetap HOLD sampai ownership/compatibility/rollback dipastikan.
- Audit/developer handoff: Repo Chat memimpin evidence/Notion/GitHub; executor capable harus menjalankan actual build/test nanti sesuai task; tidak ada executor coding/builder yang dijalankan pada checkpoint ini. Task tetap PROSES.
- Audit **fungsi/kontrak terpilih** lebih mendalam: `docs/audits/WEB_REFACTOR_CONTRACT_TRACES_2026-10-13.md`; ditelusuri jalur auth/RBAC/reauth, Telegram proof single-use, commerce order/payment/manual checkout/PAID entitlement, PARKIR DOKU webhook, legacy PAYMENT Telegram worker dan frontend. Code paths checked; **belum 120 ID diverifikasi function-level**.
- Ditemukan suite PostgreSQL **opt-in** untuk concurrency AUTH-011, source, rental, manual payment, webhook dan Payment worker; `pytest -q` reguler saja tidak membuktikan semua suite tersebut dijalankan. Gate refactor: disposable localhost PostgreSQL + exact opt-in per domain, environment `APP_ENV=test`, no production.
- `frontend/app/admin/payment/membership-management/page.tsx` sekitar **2.272 baris** dan `frontend/components/app-shell.tsx` **1.137 baris** — kandidat modularisasi dengan parity UI/permission. Bukan klaim defect.
- **Risk gating:** shared WEB↔PAYMENT writer/DB ownership, auth+Telegram replay/concurrency dan canonical paid/entitlement harus diputuskan/diuji sebelum Go port. PROVIDER/PRD bot tetap PARKIR. Automated tests/browser/migration tetap **NOT RUN** pada audit source.
- **CONFIRMED DIRECT WRITES dari source WEB ke domain PAYMENT:** `payment_package_write_service.create_package` menulis VipPackage; `payment_promo_management_service.create_payment_promo` menulis Promo; `payment_membership_write_service.revoke_membership` mengubah VipEntitlement/MemberLink; `payment_transaction_decision_service.queue_transaction_decision` mengantrikan TelegramAction dengan idempotency, environment gates dan audit. **Ini bukan sekadar shared schema:** Go port/DB split dapat mematahkan operasi WEB existing kecuali command/worker boundary diganti aman. Evidence ditambahkan ke `docs/audits/WEB_REFACTOR_CONTRACT_TRACES_2026-10-13.md`.
- Next audit gate: verifikasi authoritativeness/read/write per Payment aggregate dari repo WEB saja, buat consumer inventory dan contract/parity harness, dokumentasikan unknown bot-side contract tanpa inspeksi repo sibling. User tidak perlu domain/live credentials.




## BELUM

Tidak ada.

## BLOCKED

Tidak ada.

## PARKIR

- VIR-WEB-002 — Payment Gateway Web — seluruh KlikQRIS/DOKU/provider credential, live webhook, dan real-provider E2E diparkir OWNER.
- VIR-WEB-003 — Rental payment flow
- VIR-WEB-004 — Source Sale payment flow
- VIR-WEB-005 — Rental R03 continuation
- VIR-WEB-006 — MEDIA/MENFESS integration continuation

Semua tetap deferred sampai OWNER membuka kembali scope terkait.

## DONE

### VIR-WEB-010 — Global WEB Payment Settings (OWNER ON/OFF)

**Status:** DONE  
**Master Checklist/domain:** `COM-007` (Commerce manual payment extension), `AUTH-010` (sensitive OWNER re-auth). `COM-008`–`COM-010` tetap PARKIR.  
**Keputusan OWNER:** 2026-10-09 — satu setelan metode pembayaran untuk seluruh checkout WEB; konfigurasi payment setiap Telegram Bot tetap mandiri.

#### Verifikasi final dan penyelesaian (2026-10-12)

- Implementasi source dan tests Kilo lokal pada kandidat terintegrasi `0bdc4932ad02d771c9ccb229a577030f83367599` (diteruskan dalam `b06141434db13d257c0e480147bac1c685898415` dengan commit ledger-only) dilaporkan: **168 focused backend passed**, **1920 full backend passed / 27 skipped**, **frontend lint/build PASS**, Alembic PostgreSQL offline SQL dan single head `c19d5e7a2b40` PASS.
- **VPS Lead melaporkan PASS** pada exact kandidat `b06141434db13d257c0e480147bac1c685898415` menggunakan PostgreSQL disposable terisolasi pada `/opt/viralinmas-web-010-isolated-01`: identitas DB, Alembic `upgrade/current/check`, QRIS/DANA default OFF, dan concurrent approval/race test. Masalah awal sebatas setup runner; **tidak perlu perubahan source**. Disposable PostgreSQL dihentikan/dibersihkan.
- Pengujian ini dilaporkan executor/OWNER; GPT Chat **tidak menjalankan ulang**. **Browser/responsive QA: NOT RUN** (runner tidak tersedia). Test contract mensyaratkannya **bila runner tersedia**, bukan gate source-complete DONE. Tetap perlu pemeriksaan UI sebelum penggunaan nyata.
- `main` hanya mendapat perubahan baru `AGENTS.md` dan task ledger setelah kandidat dites; penggabungan mempertahankan AGENTS terbaru dan **tidak mengubah blob source/test terverifikasi**. Semua fitur PG nyata tetap PARKIR.
- **Status: DONE source/repository setelah merge/push main diverifikasi**. Tidak ada deploy/production mutation, credential live, atau perubahan repo lain. Merge `main` **bukan** izin deploy production.

#### Tujuan

OWNER dapat mengaktifkan/menonaktifkan masing-masing metode **QRIS manual** dan **DANA manual** lewat dashboard WEB, berlaku global untuk semua checkout WEB tanpa pengaturan metode berdasarkan produk, jenis offer, rental, atau source sale. Payment Gateway tetap disabled/PARKIR sampai task/provider terpisah diizinkan.

#### Scope

1. Audit implementasi existing `COM-007` dan konfigurasi manual payment runtime/allowlist. Tambahkan penyimpanan pengaturan metode global yang aman, default fail-closed, beserta migration bila diperlukan; jangan mengedit file `.env` lewat dashboard. Perubahan harus backward-compatible dan tidak mengaktifkan transaksi nyata/demo otomatis.
2. OWNER payment-settings UI/API untuk **ON/OFF QRIS manual dan DANA manual secara independen**, status aktual, konfirmasi, fresh OWNER re-auth, audit before/after; ADMIN/customer tidak dapat mengubah setting.
3. Server-side checkout hanya menawarkan/menerima metode manual yang aktif dan valid konfigurasi pembayaran; tidak cukup hanya hide frontend. Metode global untuk semua **offer yang benar-benar siap/diizinkan dijual**; product readiness/allowlist existing tetap ditegakkan.
4. Pertahankan instruksi QRIS image HTTPS dan DANA existing. Pengelolaan perubahan tujuan rekening/QRIS/credential yang belum memiliki kontrak aman tidak boleh dipaksakan ke task ini.
5. OFF berlaku untuk **checkout baru**, tidak boleh menghapus/mengubah status/order/payment/proof lama atau menghalangi OWNER review/approval yang sudah pending. Jalur canonical PAID/entitlement dan idempotency/concurrency tetap satu.
6. Tampilkan Payment Gateway sebagai **unavailable/read-only** bila UI memerlukannya; tidak boleh mengaktifkan provider nyata ataupun menawarkan checkout PG hanya karena flag UI.
7. UX mobile-first konsisten dengan `docs/design/DESIGN.md`; update hanya dokumen source/design/checklist/PRD dan Notion yang terdampak.

#### Acceptance

1. Dua toggle QRIS/DANA bekerja global tanpa konfigurasi per produk, dan status sesungguhnya sama antara API, checkout, dan dashboard.
2. OWNER-only mutation dengan fresh re-auth, alasan/confirmation yang tepat, dan audit; negative tests memastikan ADMIN/customer/anonymous ditolak.
3. Backend menolak checkout baru untuk metode OFF/invalid dan tidak membocorkan detail pembayaran yang tidak aktif; produk demo/tidak siap tetap tidak bisa menerima uang nyata.
4. Checkout/payment manual yang telah tercipta tetap dapat dituntaskan dengan aman setelah metode OFF; replay/double click/race tidak menimbulkan double PAID/entitlement.
5. Tidak ada aktivasi PG, webhook, provider credential, ataupun perubahan bot lain.
6. Test contract benar-benar dijalankan sesuai risiko, hasil evidence dicatat; perubahan source, tests, docs, dan Notion disinkronkan sebelum DONE.

#### Test contract

- Focused backend tests untuk settings RBAC/re-auth/audit, method visibility/enforcement, backwards compatibility, pending-payment semantics, idempotency/concurrency dan negative tests.
- Proportional/full backend regression berdasarkan impact; Alembic upgrade/head/check di disposable PostgreSQL bila schema berubah, termasuk PostgreSQL race checks yang relevan.
- Frontend lint/build dan UI responsive/browser flow QA bila runner tersedia; bukti `NOT RUN` tidak boleh diubah menjadi PASS.
- Executor/runner capability-first; bila acceptance yang diwajibkan tidak dapat dijalankan, push candidate task branch exact SHA dan gunakan runner lain/isolated staging lewat OWNER-run hanya jika dibutuhkan.

#### Batasan

- **Tidak** implement Payment Gateway nyata (`VIR-WEB-002`, `COM-008`–`COM-010` masih PARKIR); tidak ada live API key, provider webhook, atau real-money E2E.
- **Tidak** menambah bank/e-wallet baru, per-product payment settings, product rental/source delivery, atau update konfigurasi pembayaran masing-masing Telegram Bot.
- Hanya repo `faiqulhikam07/viralinmas-web`; tidak ada mutation repo bot lain, VPS, production, database live, atau deploy.
- Git mode **AGENT-AUTO** untuk implementation setelah task dimulai; tidak melakukan coding atau mengubah status ke PROSES selama task baru hanya didaftarkan.

#### Rencana awal (historis)

Executor yang ditugasi nanti mengubah BELUM → PROSES, menginspeksi source WEB terkini, mengimplementasikan scope terkunci, menjalankan test contract, lalu merge/push `main` hanya setelah PASS; Repo Chat audit GitHub dan sinkron Notion.


#### Riwayat blocker pengujian (2026-10-09, teratasi)

- Implementasi source, UI, migration, dan targeted tests sudah ditulis pada branch `feat/vir-web-010-global-payment-settings`.
- Audit statis struktur/source: PASS (15 pemeriksaan); ini **bukan** PASS automated regression.
- GitHub Actions CI candidate, termasuk run [37963823330](https://github.com/faiqulhikam07/viralinmas-web/actions/runs/37963823330), berakhir FAILURE **sebelum menjalankan satu pun step** pada backend/frontend/deployment (semuanya `steps: []`); required tests = **NOT RUN**, bukan test failure source.
- **Status BLOCKED** sampai runner lain benar-benar menjalankan required backend tests, disposable PostgreSQL/Alembic, frontend lint/build dan acceptance yang relevan. Jangan merge candidate source ke main atau mengklaim task DONE tanpa bukti PASS.
- Tidak ada akses VPS, deployment production, provider live, atau mutation repo lain.

#### Kilo local verification — laporan OWNER (2026-10-11)

- Exact kandidat ter-push: `273ef98971579669dcdb62dc90e84e799f7d2a91` di `feat/vir-web-010-global-payment-settings`. Commit diverifikasi lewat GitHub; `AGENTS.md` candidate sama dengan latest main yang dicek dan guard-count test terbarui ke 64.
- Laporan hasil pengujian Kilo lokal **(dilaporkan executor, bukan dijalankan ulang oleh Repo Chat)**: focused backend **147 passed** setelah pembetulan guard-count 63→64; full backend **1920 passed / 27 skipped**; frontend lint/build **PASS**, `git diff --check` **PASS**; Alembic single head `c19d5e7a2b40` dan offline SQL render **PASS**.
- **NOT RUN:** disposable PostgreSQL `alembic upgrade head/current/check`, PostgreSQL manual-payment race opt-in, dan browser/responsive QA. Percobaan SQLite `alembic upgrade head` gagal di revisi historis `ba2e748bf9f7` (dialek SQLite tidak cocok); bukan pengganti validasi migration PostgreSQL.
- `main` telah maju secara terpisah dari merge-base `fda563078a0700f1877f08662fa6025bd9475f5c` sebagai dasar historis; **bukan acuan merge otomatis** — selalu verifikasi merge-base terbaru dari Git sebelum integrasi. Candidate masih diverged terhadap main; jangan force/reset/overwrite unrelated changes.
- **Status tetap BLOCKED**. Source kandidat tidak di-merge sebelum required test dengan runner PostgreSQL terisolasi benar-benar PASS dan kontrak QA dicek. Owner menunda staging; jangan melakukan SSH/VPS, migration live, ataupun deploy otomatis.

#### Kilo local re-verification — integrated candidate (2026-10-11, historis)

- Kilo local (PC/warnet) melaporkan kandidat **`b06141434db13d257c0e480147bac1c685898415`** telah dipush; pengujian dilakukan terhadap **`0bdc4932ad02d771c9ccb229a577030f83367599`**, disusul commit **hanya dokumentasi ledger**. Source candidate saat itu tidak berubah.
- **Dilaporkan Kilo PASS (belum dijalankan ulang Repo Chat):** focused backend 168 passed; full backend 1920 passed/27 skipped; frontend lint/build PASS; git diff --check PASS; Alembic single head `c19d5e7a2b40` dan PostgreSQL-dialect offline SQL render PASS.
- **NOT RUN:** PostgreSQL disposable `alembic upgrade/current/check`; `test_commerce_manual_payment_postgres.py` concurrency/race; browser/responsive QA. Docker tidak tersedia; service PostgreSQL 18 host memerlukan password yang tidak dimiliki, tidak digunakan; cluster `initdb` test-only crash `0xC0000142`/`487` lalu dibersihkan. Jangan gunakan DB host tak terverifikasi.
- GitHub compare saat audit: task branch **ahead of main, behind 0** (per 2026-10-11), source belum di-merge. Tetap verifikasi ulang sebelum merge.
- **BLOCKED tetap berlaku** sampai required PostgreSQL migration/race test pada DB test terisolasi PASS. OWNER menunda VPS staging; jangan mengaksesnya tanpa instruksi. Browser QA masih NOT RUN dan harus dilaporkan secara jujur sesuai gate task.

### VIR-WEB-009 — Pre-deploy QA via VPS Staging

**Status:** DONE

**Master Checklist / Product Areas**
- `DEPLOY-001` — environment/deploy contract.
- `AUTH-010` — fresh OWNER re-auth untuk aksi sensitif.
- `AUTH-011` — customer Telegram passwordless/session boundary.
- `COM-007` — Commerce manual QRIS/DANA + proof/review/canonical PAID.
- `COM-015` — Customer Portal dashboard.
- `COM-016` — customer order/payment history.

#### Hasil & verifikasi

- VPS STAGING terisolasi berjalan di `/opt/viralinmas-web-staging` dengan API `127.0.0.1:8100`, frontend `127.0.0.1:3100`, dan PostgreSQL staging terpisah; production credential/data tidak dipakai.
- Backend full regression: **1915 passed / 26 skipped**. Satu false negative awal berasal dari environment harness yang membawa variable gateway staging; targeted clean-environment regression kemudian PASS dan full suite bersih PASS.
- PostgreSQL approval/concurrency race: **PASS**. Alembic upgrade/current/check: **PASS**. Frontend lint/build dan deployment-contract checks: **PASS**.
- Chromium browser QA: **PASS** untuk customer + OWNER flow, QRIS approval, DANA rejection, proof validation/download, ownership isolation, canonical PAID + exactly-once entitlement, serta queue cleanup.
- Responsive browser QA: **PASS** pada **1440x900 / 768x1024 / 390x844** tanpa horizontal overflow pada route yang diuji.
- Harness browser diperketat agar tetap menangkap runtime error namun mengabaikan probe auth **401 expected** untuk anonymous/pre-login flow.
- Tidak ada real-money/provider-live mutation dan tidak ada production deployment pada task ini.

**Final verdict:** **READY FOR PRODUCTION** — artinya scope WEB saat ini lolos gate staging dan siap masuk proses deploy production terpisah setelah izin OWNER; bukan berarti production sudah dideploy.

- VIR-WEB-001 — Auth/Security AUTH-003–AUTH-011
- VIR-WEB-007 — Customer Portal Phase 1: Dashboard + Order/Payment History
  - /app dashboard customer, recent orders/payments, dan empty state selesai.
  - order/payment list-detail customer selesai dengan ownership backend existing dan field customer-safe.
  - CI branch final: backend 1907 passed / 25 skipped; Alembic head/check PASS; frontend lint/build PASS; deployment-config checks PASS.
  - Browser QA dan git diff --check tidak dijalankan pada executor ini, jadi tidak diklaim PASS.

### VIR-WEB-008 — Commerce Manual Payment + Deploy Readiness

#### Tujuan

Membawa WEB ke kondisi deploy-ready untuk scope saat ini dengan perubahan tipis: rapikan gap kecil yang memang menghambat, tambahkan pembayaran manual Commerce, pertahankan payment-gateway abstraction untuk Midtrans nanti, dan jangan memperluas scope ke bot/repo lain.

#### Scope

- Audit source aktual WEB dan lakukan refactor/polish tipis hanya bila diperlukan untuk flow Commerce/deploy-readiness; jangan redesign besar.
- Tambahkan **Commerce Manual Payment** untuk metode **QRIS manual** dan **DANA manual**.
- Flow manual wajib memakai domain `CommerceOrder` / `CommercePayment`; **jangan** memakai atau mengubah flow Payment Bot `Manual Sale / Manual Claim`.
- Customer dapat memilih metode manual, melihat instruksi pembayaran, lalu upload bukti transfer.
- Bukti pembayaran memiliki state review yang jelas; selama menunggu review payment belum boleh dianggap lunas.
- OWNER dapat melihat queue/detail bukti, lalu approve/reject. Approve harus memakai/reuse jalur canonical payment/finalization yang ada agar status `PAID` dan entitlement tidak membentuk pipeline kedua; reject tidak boleh memberi entitlement.
- Aksi approve/reject sensitif wajib mengikuti auth/re-auth, audit, ownership, idempotency, dan concurrency safety existing.
- Upload proof wajib memiliki validasi aman (jenis/ukuran/file handling) dan tidak membocorkan path/internal secret.
- Commerce dummy/demo tetap boleh dipakai untuk presentasi awal, tetapi harus jelas sebagai demo dan tidak boleh membuat customer tanpa sengaja melakukan pembayaran nyata untuk data dummy.
- Pertahankan provider-neutral payment abstraction agar **Midtrans** dapat ditambahkan kemudian tanpa refactor ulang Commerce.
- Payment Gateway real, credential, webhook live, dan real-provider E2E tetap PARKIR.
- Verifikasi deploy-readiness di level repo: focused tests, proportional/full regression sesuai risiko, Alembic dengan disposable PostgreSQL, frontend lint/build, deployment configuration checks, dan browser/E2E QA yang dapat dijalankan tanpa production.
- Update docs yang relevan sesuai hasil implementasi.
- Tambahkan warning di `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`: Master Checklist adalah dokumentasi OWNER; data/task/keputusan lama tidak boleh dihapus hanya untuk merapikan. Task baru ditambahkan sesuai scope; bila perlu reorganisasi, history lama wajib dipertahankan atau dipindah ke archive dengan referensi jelas.

#### Acceptance

1. Customer Commerce dapat menjalankan pembayaran manual QRIS/DANA dari order yang valid dan mengirim bukti pembayaran.
2. OWNER memiliki review flow yang jelas untuk approve/reject bukti manual.
3. Payment hanya menjadi `PAID` setelah approval yang valid; replay/double-click/concurrent approval tidak membuat double payment atau double entitlement.
4. Flow manual tetap terpisah dari Payment Bot manual sale/claim dan tidak menyentuh repo PAYMENT.
5. Customer tidak dapat melihat/mengubah payment/order milik customer lain.
6. Dummy/demo commerce tidak tersamarkan sebagai transaksi live.
7. Provider abstraction tetap siap untuk Midtrans; tidak ada credential/provider live yang diperlukan agar task DONE.
8. Automated tests dan validation gates yang relevan benar-benar dijalankan; jangan klaim PASS bila tidak dijalankan.
9. Master Checklist mendapat preservation warning tanpa menghapus data historis yang sudah ada.
10. Implementasi, tests, docs, commit, merge/push `main`, dan verifikasi remote selesai sebelum status task menjadi DONE.

#### Out of scope

- Repo PAYMENT, MEDIA, MENFESS, POSTX.
- Update/parity fitur terbaru Payment Bot; itu dibuat sebagai task WEB terpisah setelah manual payment selesai.
- Control/management Telegram Bot baru.
- Full rental provisioning/runtime dan full source-code delivery/license final di luar kebutuhan flow payment ini.
- KlikQRIS/DOKU historical branch revival.
- Midtrans credential, sandbox/live callback, webhook production, real-money E2E.
- Production/VPS/runtime/deploy/migration production.

#### Hasil & verifikasi

- Implementasi Commerce QRIS/DANA manual, upload bukti privat, review OWNER dengan re-auth, dan finalisasi entitlement canonical telah masuk `main` pada `dd566b1983402e728c6efffc6d16cabc67225d99`.
- CI branch [37657932416](https://github.com/faiqulhikam07/viralinmas-web/actions/runs/37657932416): backend 1915 passed / 26 skipped; uji race PostgreSQL 1 passed; Alembic upgrade/head/check PASS; frontend lint/build PASS; deployment configuration PASS.
- Browser QA dan transaksi nyata tidak dijalankan; keduanya UNVERIFIED. Tidak ada deploy, VPS, atau production mutation.

Implementation/test/merge evidence tetap tersedia di source, tests, Git history, CI, CHANGELOG, dan canonical project docs.

## Sync & VPS

VIR-WEB-008 disinkronkan ke Notion sebagai BELUM pada 2026-10-07 dan DONE pada 2026-10-08 setelah merge/push main serta verifikasi CI. Semua task baru wajib sinkron Notion ↔ GitHub di awal dan akhir.

WEB memakai `docs/design/DESIGN.md` sebagai authority desain. Shared semantics bot berada di Project `VIRALINMAS_GPT_RULES.md`; detail UX tiap bot berada di repo `docs/UX_STANDARD.md`.

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Tidak ada production/provider/live mutation tanpa izin OWNER eksplisit.
