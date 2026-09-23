# Deployment

Dokumen ini menjelaskan boundary deployment. Command production terperinci dan
terkini berada di [`../../deploy/README.md`](../../deploy/README.md).

## Status

- Target public-commerce split baru (Netlify storefront + VPS API) disiapkan
  di [`PUBLIC_COMMERCE_SPLIT.md`](PUBLIC_COMMERCE_SPLIT.md), tetapi **belum
  deployed**.
- Script production, PM2 config, Nginx bootstrap/final config, TLS flow,
  preflight, backup, migration, dan readiness checks tersedia.
- P14 local rehearsal additionally proves the backup/restore drill with local
  PostgreSQL binaries; Docker remains optional for client/server version
  matching, not a mandatory harness dependency.
- Target legacy/full-VPS: `viralinmas.biz.id` melayani frontend dan API
  same-origin.
- Target split baru: `viralinmas.biz.id` di Netlify dan
  `api.viralinmas.biz.id` di VPS; keduanya masih preparation-only.
- Status online production saat ini: `UNKNOWN`.
- Production deployment tidak dijalankan sebagai bagian dari dokumen ini.
- Web/API dan Payment Bot memakai **env file terpisah**:
  `shared/web.env` untuk Web/FastAPI runtime, `shared/payment.env` untuk
  Telegram Payment Bot runtime. Keduanya dapat merujuk ke `DATABASE_URL`
  PostgreSQL yang sama, tetapi tidak boleh berbagi satu env file. Template
  production ada di `deploy/production-web.env.example` dan
  `deploy/production-payment.env.example`. Deploy script memuat `payment.env`
  hanya untuk Payment Bot steps (install, storage check, PM2 reload) dan
  `web.env` untuk Web/API steps.

Current non-secret topology:
[`INFRASTRUCTURE_CURRENT.md`](../workspace/INFRASTRUCTURE_CURRENT.md).

## Development

Development memakai Docker PostgreSQL lokal, FastAPI port 8000, dan Next.js
port 3000. Jangan menggunakan production database atau Telegram live execution.

## Staging

Code menyediakan environment value `staging`, recipient isolation, dan smoke
tooling. Environment staging permanen beserta URL/deployment process:
`TODO: NEED TO VERIFY`.

## Production contract

- Kira-kira 4 GB RAM tersedia.
- Python 3.12, Node.js/npm, PM2, Git, curl, PostgreSQL client, Nginx, dan
  Certbot tersedia sesuai tahap setup.
- Repository web dan bot berada pada layout yang ditentukan runbook.
- Shared environment files berizin `600` di `/root/viralinmas/shared/`.
  `web.env` untuk Web/API runtime, `payment.env` untuk Payment Bot runtime.
  Keduanya dapat merujuk ke `DATABASE_URL` PostgreSQL yang sama.
- Web dan bot memakai satu PostgreSQL.
- Frontend API base `/api/v1`.
- Storage bot `postgres`.
- Bot token web dan bot konsisten.
- Nginx mengarahkan domain ke frontend dan API.
- Deployment dijalankan manusia setelah preflight.
- PM2 config currently defines only `viralinmas-api`, `viralinmas-web`, and
  `payment-bot`. Transaction, membership, broadcast, expiry, and monitor
  workers are recommendations requiring explicit owner authorization; they are
  not active processes by implication.
- Login rate limiting is in-process memory. With the configured two Uvicorn
  workers, each worker maintains an independent limiter; this is local
  protection, not a distributed/global production control.

## Urutan aman

1. Review Git state dan pastikan kedua repository clean.
2. Isi/verify restricted environment tanpa mencetak nilainya. Web/API memakai
   `web.env`; Payment Bot memakai `payment.env`. Keduanya dapat berbagi
   `DATABASE_URL` yang sama.
3. Jalankan preflight.
4. Buat dan verifikasi backup sebelum release code.
5. Inspect revision database dan single-head graph.
6. Setup/repair Nginx dan TLS jika diperlukan.
7. Jalankan deployment script setelah owner authorization.
8. Periksa PM2 dan operational readiness.
9. Lakukan smoke test dengan akun yang diizinkan.

Deployment script melakukan fast-forward update, dependency install, PostgreSQL
backup, Alembic upgrade, frontend build, PM2 start/reload, dan readiness
verification.

## Rollback

Code rollback dapat dilakukan dengan memilih revision Git yang telah
diverifikasi dan restart service secara terkontrol. Database restore bersifat
manual dan eksplisit dari backup yang dicetak sebelum migration.

Tidak ada automated one-command rollback pada repository saat ini. Jangan
menjalankan Alembic downgrade atau restore tanpa memahami migration dan dampak
data.

### Downgrade lintas revisi TIDAK atomik (terbukti)

Direhearsal di disposable PostgreSQL oleh
`tests/test_broadcast_b09b_migration_postgres.py`. Harness itu memakai
`transaction_per_migration=True`, dan perilaku yang sama berlaku untuk Alembic
lain pada PostgreSQL dengan transactional DDL:

- satu perintah `alembic downgrade <revisi_lama>` menjalankan setiap revisi
dalam transaksinya sendiri;
- bila guard pada revisi ke-N menolak, revisi-revisi di atasnya **sudah commit**
dan tabelnya sudah hilang — yang tersisa adalah revisi tepat di atas guard;
- guard hanya melindungi step miliknya sendiri: kolom, constraint, dan baris
  pada migration itu tetap utuh.

Konsekuensi operasional: jangan memakai `downgrade` ke revisi yang jauh di
belakang sebagai mekanisme rollback. Rollback schema lintas milestone harus
berupa restore dari backup (lihat `deploy/README.md`), bukan downgrade
berantai.

## Troubleshooting terverifikasi

- Preflight menolak RAM tidak cukup, command hilang, repository hilang,
  environment invalid, atau database unreachable.
- Deployment menolak tracked/untracked changes.
- Health endpoint dapat HTTP 200 saat degraded; gunakan operational payload
  check.
- `502 Bad Gateway`: periksa proses PM2 target, port 3000/8000, lalu log Nginx.
- TLS repair: pastikan DNS apex dan `www` menuju VPS serta ACME route dapat
  melayani challenge.
- Frontend API error production: pastikan build memakai `/api/v1`.
