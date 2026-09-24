# Deployment

Dokumen ini menjelaskan boundary deployment. Command production terperinci dan
terkini berada di [`../../deploy/README.md`](../../deploy/README.md).

## Status

- Public-commerce split (Netlify storefront + VPS API) **sudah deployed**;
  detail dan evidence boundary ada di
  [`PUBLIC_COMMERCE_SPLIT.md`](PUBLIC_COMMERCE_SPLIT.md).
- Production baseline yang dilaporkan owner: `main @ 0769c2f`, database head
  `c4a91f2e7b60`.
- Script production, PM2 config, Nginx bootstrap/final config, TLS flow,
  preflight, backup, migration, dan readiness checks tersedia.
- P14 local rehearsal additionally proves the backup/restore drill with local
  PostgreSQL binaries; Docker remains optional for client/server version
  matching, not a mandatory harness dependency.
- Legacy/full-VPS: `viralinmas.biz.id` melayani frontend dan API same-origin;
  artefaknya tetap ada sebagai referensi, bukan topology live saat ini.
- Current split: `viralinmas.biz.id` di Netlify dan
  `api.viralinmas.biz.id` di VPS Nginx → FastAPI `127.0.0.1:8000`.
- Current PM2 inventory dari owner: `payment-bot`, `9router`, `viralinmas-api`,
  dan dedicated `viralinmas-login-bot`.
- Rekonsiliasi repository ini tidak menjalankan deployment, restart, atau
  migration production.
- Web/API dan Payment Bot memakai **env file terpisah**:
  `shared/web.env` untuk FastAPI/Customer Login Bot runtime,
  `shared/payment.env` untuk
  Telegram Payment Bot runtime. Keduanya dapat merujuk ke `DATABASE_URL`
  PostgreSQL yang sama, tetapi tidak boleh berbagi satu env file. Template
  production ada di `deploy/production-web.env.example` dan
  `deploy/production-payment.env.example`. Current Web deploy script hanya
  memuat `web.env` untuk API/Login Bot; `payment.env` dan Payment Bot dikelola
  oleh workflow terpisah.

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
- Python 3.12, Node.js, PM2, Git, curl, PostgreSQL client, Nginx, dan
  Certbot tersedia sesuai tahap setup.
- Repository Web berada pada layout yang ditentukan runbook.
- Shared environment files berizin `600` di `/root/viralinmas/shared/`.
  `web.env` untuk Web/API runtime, `payment.env` untuk Payment Bot runtime.
  Keduanya dapat merujuk ke `DATABASE_URL` PostgreSQL yang sama.
- Web memakai PostgreSQL production yang tervalidasi; runtime lain berada di
  luar current Web deploy workflow.
- Netlify frontend memakai API base absolut
  `https://api.viralinmas.biz.id/api/v1` dan
  `NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront`.
- Public Login Bot handle berasal dari
  `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME`; token/proof secret tetap hanya di
  restricted VPS environment.
- Payment Bot storage tetap PostgreSQL, tetapi lifecycle/runtime-nya berada di
  luar current Web deploy script.
- Token/expected bot identity pada Web API health contract harus sesuai dengan
  runtime yang dipantau; script tidak membaca `payment.env` untuk memastikannya.
- Nginx VPS melayani `api.viralinmas.biz.id` saja pada topology split dan
  mem-proxy ke loopback FastAPI. `router.viralinmas.biz.id` tidak dikelola oleh
  konfigurasi ini.
- Deployment dijalankan manusia setelah preflight.
- PM2 config mendefinisikan `viralinmas-api`, dedicated
  `viralinmas-login-bot`, legacy `viralinmas-web`, dan `payment-bot`.
  Production split tidak menjalankan legacy `viralinmas-web`; `9router`
  dikelola di luar config repository ini. Transaction, membership, broadcast,
  expiry, and monitor
  workers are recommendations requiring explicit owner authorization; they are
  not active processes by implication.
- Login rate limiting is in-process memory. With the configured two Uvicorn
  workers, each worker maintains an independent limiter; this is local
  protection, not a distributed/global production control.

## Urutan aman

1. Review Git state dan pastikan repository Web clean.
2. Isi/verify restricted `web.env` tanpa mencetak nilainya. Payment Bot dan
   `payment.env` berada di luar workflow ini.
3. Jalankan preflight.
4. Buat dan verifikasi backup sebelum release code.
5. Inspect revision database dan single-head graph.
6. Setup/repair Nginx dan TLS jika diperlukan.
7. Jalankan deployment script setelah owner authorization.
8. Periksa PM2 dan operational readiness.
9. Lakukan smoke test dengan akun yang diizinkan.

`deploy/scripts/deploy-production.sh` adalah workflow current Web split untuk
sisi VPS: ia melakukan fast-forward repository Web, dependency backend,
PostgreSQL backup, Alembic upgrade, start/reload `viralinmas-api` dan
`viralinmas-login-bot`, serta API readiness verification. Storefront Netlify,
Payment Bot, 9Router, dan legacy PM2 frontend tidak dikelola script tersebut.
Eksekusi tetap memerlukan review dan otorisasi production baru.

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
- `502 Bad Gateway`: periksa `viralinmas-api`, port 8000, lalu log Nginx.
- TLS repair: pastikan DNS `api.viralinmas.biz.id` menuju VPS serta ACME route dapat
  melayani challenge.
- Frontend API error production: periksa environment/build Netlify dan API base
  absolut `https://api.viralinmas.biz.id/api/v1`.
