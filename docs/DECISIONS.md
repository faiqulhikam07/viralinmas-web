# Technical Decisions

Hanya keputusan yang dapat diverifikasi dari code, migration, tests, atau
deployment files yang dicatat di sini.

## PostgreSQL sebagai production source of truth

Status: Accepted.

Web, bot, worker, entitlement, dan audit state production menggunakan satu
database PostgreSQL. Production preflight menolak URL database yang berbeda.

## SQLite hanya compatibility bot non-production/legacy

Status: Accepted.

Bot mendukung `sqlite` dan `postgres`, tetapi deployment production mewajibkan
`PAYMENT_STORAGE_BACKEND=postgres`.

## Same-origin production API

Status: Accepted.

Frontend production menggunakan `/api/v1` melalui Nginx untuk menghindari
mixed-origin configuration.

## Effective active entitlement

Status: Accepted pada web.

```text
status active
AND expiry null atau masih di masa depan
```

Expired stored-active record tidak dihitung aktif oleh web. Penerapan contract
ini pada seluruh helper bot belum lengkap dan menjadi known follow-up.

## Configurable package duration

Status: Accepted.

`duration_days=NULL` adalah lifetime; angka valid 1–3650. Grant/renewal
menghasilkan atau memperpanjang `expires_at`.

## Persistent expiry reminder

Status: Accepted.

Reminder hanya H-3 dan H-1. Idempotency key mencakup entitlement, reminder day,
dan expiry snapshot agar renewal dapat membuat siklus baru tanpa duplicate.

## Telegram delivery ambiguity

Status: Accepted.

HTTP 429 dapat retry sesuai jadwal. Network timeout atau error dengan hasil
pengiriman tidak pasti ditandai failed tanpa resend otomatis.

## Explicit broadcast dispatch

Status: Accepted.

Job baru `planned`. Worker hanya memproses job setelah OWNER mengisi
`execution_requested_at` melalui confirmation `"SEND"`.

## Human-gated production deployment

Status: Accepted.

AI dapat menyiapkan dan mengaudit. Owner/manusia menjalankan production setelah
preflight. Merge ke `main` bukan deployment approval.

## Repository documentation sebagai continuity layer

Status: Accepted.

README adalah master map; detail berada di `docs/`; code/migrations/tests tetap
lebih authoritative daripada prose.
