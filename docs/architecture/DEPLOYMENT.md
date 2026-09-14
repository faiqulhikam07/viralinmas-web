# Deployment

Dokumen ini menjelaskan boundary deployment. Command production terperinci dan
terkini berada di [`../../deploy/README.md`](../../deploy/README.md).

## Status

- Script production, PM2 config, Nginx bootstrap/final config, TLS flow,
  preflight, backup, migration, dan readiness checks tersedia.
- Target domain: `viralinmas.biz.id`.
- Status online production saat ini: `UNKNOWN`.
- Production deployment tidak dijalankan sebagai bagian dari dokumentasi ini.
- Owner context terbaru menempatkan Payment runtime pada SumoPod dan memakai
  `/root/viralinmas/shared/payment.env`; script repository masih default ke
  `shared/web.env`. Ini adalah **DOC/CODED-RUNBOOK CONFLICT** yang wajib
  diselesaikan sebelum deploy.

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
- Shared environment file berpermission `600`.
- Web dan bot memakai satu PostgreSQL.
- Frontend API base `/api/v1`.
- Storage bot `postgres`.
- Bot token web dan bot konsisten.
- Nginx mengarahkan domain ke frontend dan API.
- Deployment dijalankan manusia setelah preflight.

## Urutan aman

1. Review Git state dan pastikan kedua repository clean.
2. Isi/verify restricted environment tanpa mencetak nilainya.
3. Jalankan preflight.
4. Setup/repair Nginx dan TLS jika diperlukan.
5. Jalankan deployment script.
6. Periksa PM2 dan operational readiness.
7. Lakukan smoke test dengan akun yang diizinkan.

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
