# Project Context

## Tujuan

VIRALINMAS Web adalah control plane internal untuk membantu owner dan admin
mengelola operasional Payment Bot, transaksi, paket VIP, membership Telegram,
support, broadcast, dan audit dari satu antarmuka.

Repository pasangan:
[`bot-payment`](https://github.com/faiqulhikam07/bot-payment).

## Pengguna

| Pengguna | Peran |
|---|---|
| OWNER | Seluruh fungsi control plane dan tindakan berisiko tinggi |
| ADMIN | Operasional yang diizinkan oleh RBAC |
| Pelanggan Telegram | Berinteraksi melalui Payment Bot, bukan dashboard |

## Business flow terverifikasi

1. Bot mencatat user, pilihan paket, transaksi, bukti pembayaran, dan state
   operasional.
2. Web membaca PostgreSQL yang sama untuk monitoring dan operasi admin.
3. Paket menentukan durasi entitlement. `NULL` berarti lifetime.
4. Akses aktif pada web memerlukan status aktif dan belum melewati expiry.
5. Personal/member links dan Telegram action outbox mendukung provisioning
   membership.
6. Bot menjadwalkan reminder H-3/H-1 berdasarkan entitlement ber-expiry.
7. Broadcast dibuat sebagai plan, lalu memerlukan explicit OWNER dispatch
   sebelum worker dapat memprosesnya.

## Fitur yang ada

- Authentication, session, RBAC, dan audit logs.
- Dashboard, analytics, admin management, bot monitoring, dan blocklist.
- Payment user, transaction, manual claim, package, channel, settings, VCS,
  support, personal link, dan membership management.
- Product catalog.
- Telegram membership/action workers.
- Broadcast templates, jobs, recipient snapshots, dispatch, cancel, retry, dan
  delivery-safety handling.
- Package duration, entitlement expiry, dan persistent expiry notifications.
- Production preflight, backup, migration, Nginx/TLS, PM2, dan readiness checks.

## Status

- Repository `main` telah memuat expiry management dan deployment hardening.
- Production deployment tooling tersedia, tetapi runtime production terkini
  adalah `UNKNOWN` dari sudut pandang repository.
- Current task adalah review konsolidasi dokumentasi, bukan feature development.
- Roadmap setelah review dokumentasi: `UNKNOWN`; owner perlu menentukan scope.

## Known gap

Web mempunyai predicate expiry-aware. Di repository bot, sebagian helper
`get_active_entitlement` dan `get_active_entitlements` legacy masih hanya
memfilter `status='active'`. Reminder expiry sendiri memfilter tanggal. Jangan
mengklaim semua access path bot sudah expiry-aware sampai gap ini diverifikasi.

## Di luar scope yang belum terverifikasi

Dokumen lama menyebut media bot, menfess bot, marketplace, POS SaaS, growth
center, licensing, dan automation platform. Implementasi komponen tersebut
tidak ada di repository ini, sehingga statusnya `UNKNOWN` dan tidak dianggap
roadmap aktif.
