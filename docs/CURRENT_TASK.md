# CURRENT TASK — WEB

## Status Owner

`DONE`

## Task Aktif

**NO ACTIVE TASK.**

Task terakhir yang diselesaikan:

**Customer Portal — Phase 1: COM-015 Dashboard + COM-016 Order/Payment History**

## Hasil

- `/app` sudah menjadi dashboard customer yang menampilkan identitas Telegram yang aman, ringkasan order/payment, ringkasan source/rental bila endpoint existing tersedia, recent orders/payments, navigasi, dan empty state.
- `/app/orders` dan detail order sudah dibuat lebih customer-friendly dalam Bahasa Indonesia.
- Detail order menggunakan snapshot order historis yang sudah tersimpan, bukan harga katalog terbaru.
- `/app/payments` dan detail payment sudah dibuat lebih customer-friendly dengan label provider/status yang manusiawi.
- Navigasi order ↔ payment tersedia.
- Tidak ada payment mutation, retry provider, gateway selector, manual mark-paid, atau perubahan schema pada task ini.
- Backend existing tetap menjadi authority untuk ownership. Test suite existing mencakup customer-owned read dan penolakan cross-customer.

## Validation

GitHub Actions untuk implementation commit `58959cebbb013e6fb55576fcdc89600cf45ed917`:

- Backend full suite: **1907 passed / 25 skipped / 0 failed**.
- PostgreSQL CI: migration `upgrade head` PASS.
- `alembic current`: `7a8b9c0d1e2f (head)`.
- `alembic check`: **No new upgrade operations detected.**
- Frontend lint: PASS.
- Frontend production build: PASS.
- Deployment configuration checks: PASS.
- Browser QA: **NOT RUN**; repo frontend tidak memiliki browser-test runner pada task ini.
- `git diff --check`: **NOT RUN** oleh executor ini; jangan mengklaim PASS.

## Keputusan OWNER — Payment Gateway

Semua Payment Gateway **PARKIR** sampai OWNER membuka kembali scope tersebut.

Termasuk:

- COM-008 Payment Gateway Adapter;
- COM-009 provider webhook acceptance;
- COM-010 real-provider checkout/E2E;
- KlikQRIS;
- DOKU;
- credential provider;
- real provider SUCCESS/webhook/PAID acceptance.

Existing code, branch, dan evidence gateway tetap dipertahankan; jangan dihapus atau dilanjutkan otomatis.

## Portfolio yang Masih Ada

Ini bukan task aktif otomatis:

- Customer Portal COM-017 s.d. COM-020 — `PLAN`.
- OPS-005 off-server/cloud backup — `PLAN`.
- Payment Gateway COM-008 s.d. COM-010 — `PARKIR`.
- Rental continuation — `PARKIR`.
- Source Code Sales continuation — `PARKIR`.
- MEDIA → WEB — `PARKIR`.
- MENFESS → WEB — `PARKIR`.
- Production deploy/migration — `PARKIR`.

## Git

Task branch:

`feat/customer-portal-dashboard-history`

Implementation commit:

`58959cebbb013e6fb55576fcdc89600cf45ed917`

## Batas

Task ini hanya repository WEB.

Tidak menyentuh:

- PAYMENT repo;
- MEDIA repo;
- MENFESS repo;
- POSTX repo;
- Notion;
- VPS/production;
- production database;
- live Telegram/payment/provider.

## Next Action

Tunggu instruksi OWNER berikutnya. Jangan membuat task baru hanya dari PRD/checklist/roadmap.
