# Batch 01 Audit — Transaction Decision Control Plane

Tanggal: 2026-09-10

## Tujuan batch

Memindahkan **kontrol keputusan transaksi** dari owner-panel Telegram ke web tanpa membuat false-approved state sebelum worker Telegram/finalizer aman tersedia.

## Yang selesai

- Readiness API per transaksi.
- OWNER-only queue approve dengan konfirmasi literal `APPROVE`.
- OWNER-only queue reject dengan konfirmasi literal `REJECT` + alasan.
- Action type `payment_transaction_approve` dan `payment_transaction_reject` memakai tabel `telegram_actions` yang sudah ada; tidak membutuhkan migration baru.
- Audit log untuk setiap decision request.
- Detail transaksi web menampilkan blocker, form keputusan, dan link Telegram Action.
- Exact `transaction_items` diwajibkan untuk approve.
- `package_type=vs` tidak boleh masuk flow approval Payment Bot biasa.
- Package yang tidak punya static `link` maupun `group_id` diblokir.
- Batch 1 selalu `execution_enabled=false` dan `worker_ready=false`.

## Yang sengaja belum dilakukan

- Tidak ada perubahan `pending -> processing -> approved`.
- Tidak ada perubahan `pending -> rejected`.
- Tidak ada Telegram `sendMessage` dari decision action.
- Tidak ada create/reuse personal invite dari transaction worker.
- Tidak ada consume/release promo oleh web decision worker.
- Tidak ada materialize/extend entitlement oleh web decision worker.

Alasan: seluruh side-effect di atas harus berada di satu worker/finalizer dengan idempotency dan recovery yang meniru final contract `payment-bot`.

## Audit gap berikutnya

### P1 — blocker operasional

1. Transaction Decision Worker/Finalizer.
2. Promo owner management.
3. Manual Sale/Claim action workflow.
4. Support reply/close/reopen.
5. Rejoin approval/recovery.

### P0 — blocker cutover production

1. Fresh snapshot source production `refactor-bot`.
2. Full import rehearsal ke PostgreSQL non-production.
3. Alembic fresh DB verification.
4. Shared schema/user/payment roundtrip antara web dan Payment Bot.
5. Data-count/reconciliation report sebelum cutover.

### Ditahan

Marketplace, public payment gateway, customer portal, dan multi-bot tetap HOLD sampai owner-panel Payment Bot parity cukup.

## Validation batch

- `python -m compileall -q app tests`: pass.
- Targeted pytest: 17 pass.
- TypeScript syntax parse pada file Batch 1: pass.
- Full FastAPI import: belum dapat dijalankan di audit environment karena `pwdlib` tidak tersedia.
- Full frontend lint/build: belum dapat dijalankan karena `node_modules` tidak disertakan di ZIP.
