# WEB — TASK LEDGER

**Repo state:** ACTIVE TASK — VIR-WEB-009  
**Updated:** 2026-10-08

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

## BELUM

### VIR-WEB-009 — Pre-deploy QA via VPS Staging

**Status:** BELUM

**Master Checklist / Product Areas**
- `DEPLOY-001` — environment/deploy contract.
- `AUTH-010` — fresh OWNER re-auth untuk aksi sensitif.
- `AUTH-011` — customer Telegram passwordless/session boundary.
- `COM-007` — Commerce manual QRIS/DANA + proof/review/canonical PAID.
- `COM-015` — Customer Portal dashboard.
- `COM-016` — customer order/payment history.

**Scope lock:** pre-deploy QA/staging untuk WEB current scope saja. Tidak membuka COM-017–020, gateway, Rental, Source, bot integration, atau production mutation.

#### Tujuan

Verifikasi WEB terbaru setelah VIR-WEB-008 secara menyeluruh melalui **VPS STAGING terisolasi** sampai dapat dinilai READY FOR PRODUCTION atau ditemukan blocker yang jelas.

#### Scope

- Fokus REPO WEB saja.
- Gunakan VPS sebagai **STAGING**, bukan production.
- Staging WEB wajib terisolasi dari production: checkout/path, process/port, database/data, credential, dan env terpisah.
- Target staging path mengikuti baseline VPS: di luar `/root/viralinmas/`, misalnya `/opt/viralinmas-web-staging`.
- QA customer flow: storefront, login/session, dashboard, order/payment history, manual QRIS/DANA test, upload bukti, pending/review state, ownership.
- QA OWNER flow: review queue/detail, proof access, approve/reject, fresh re-auth sesuai contract, canonical PAID/entitlement, replay/idempotency/concurrency.
- Browser QA desktop/tablet/mobile terhadap staging runtime.
- Jalankan focused tests, proportional/full regression, Alembic pada PostgreSQL STAGING/test, frontend lint/build, dan deployment-config checks.
- Agent/GPT menyiapkan source, workflow, test, dan command. OWNER hanya menjalankan command VPS yang diberikan dan mengirim output.
- Jangan meminta OWNER mengurus password/database rutin; staging memakai credential khusus staging/test, bukan production.
- Existing production harus di-inspect read-only dulu. Jangan hapus production untuk membuat staging.
- Setelah staging PASS, production lama boleh dihentikan sesuai izin OWNER, tetapi simpan jalur rollback sampai production baru tervalidasi.
- Tidak menyentuh PAYMENT, MEDIA, MENFESS, AUTOPOST/POSTX runtime/repo.

#### Acceptance

1. Staging WEB berjalan di VPS dengan resource yang terisolasi dari production.
2. Semua gate automated yang relevan benar-benar dijalankan dan hasil exact dicatat.
3. Browser QA desktop/tablet/mobile benar-benar dijalankan terhadap staging; jangan klaim PASS bila tidak.
4. Manual payment customer/OWNER flow terbukti aman dengan data/metode test, termasuk pending-before-approval, reject-no-entitlement, ownership, dan exactly-once finalization.
5. Staging PostgreSQL/data/credential tidak menggunakan production credential/data.
6. Existing production tidak dihapus sebagai bagian QA; bila nanti dihentikan, rollback tetap dipertahankan sampai production baru tervalidasi.
7. Tidak ada real-money/provider-live mutation.
8. Final verdict salah satu: READY FOR PRODUCTION / READY WITH NON-BLOCKING NOTES / NOT READY — BLOCKERS FOUND.
9. GitHub + Notion disinkronkan pada akhir task.

## PROSES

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

WEB memakai referensi desainnya sendiri di docs/design/DESIGN.md. VIRALINMAS_UI_UX_REFERENCE.md adalah referensi shared untuk bot Telegram PAYMENT/MEDIA/MENFESS/POSTX, bukan authority desain WEB.

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Tidak ada production/provider/live mutation tanpa izin OWNER eksplisit.
