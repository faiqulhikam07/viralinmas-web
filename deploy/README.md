# Production deployment

## Current split public-commerce deployment

`viralinmas.biz.id` saat ini adalah public storefront di Netlify dan
`api.viralinmas.biz.id` adalah FastAPI melalui Nginx di VPS. Kontrak split ada di
[`docs/architecture/PUBLIC_COMMERCE_SPLIT.md`](../docs/architecture/PUBLIC_COMMERCE_SPLIT.md),
[`netlify.toml`](../netlify.toml), template Nginx `api.viralinmas.biz.id`, dan
[`split-backend.env.example`](split-backend.env.example).

Baseline production yang dilaporkan owner adalah `main @ 0769c2f`, dengan
PostgreSQL pada `c4a91f2e7b60`. PM2 menjalankan `payment-bot`, `9router`,
`viralinmas-api`, dan dedicated `viralinmas-login-bot`; frontend tidak berjalan
di PM2. Tidak ada konfigurasi `router.viralinmas.biz.id` atau Payment Bot yang
dikelola oleh kontrak storefront ini.

`deploy/scripts/deploy-production.sh` adalah workflow **current Web split** untuk
sisi VPS saja. Script mengelola FastAPI, dedicated Customer Login Bot,
`web.env`, backup, dan migration backend. Storefront Netlify adalah target
deployment eksternal. Script tidak mengelola Payment Bot, 9Router, atau legacy
PM2 frontend `viralinmas-web`. Edit repository ini sendiri tidak menjalankan
deploy, restart, migration, backup, atau koneksi production.

> **CURRENT INFRASTRUCTURE REVIEW REQUIRED — DO NOT RUN BLINDLY.** Owner context
> terbaru menempatkan API dan Customer Login Bot pada Web runtime dengan
> environment `/root/viralinmas/shared/web.env`. Payment Bot dan 9Router adalah
> runtime terpisah yang tidak boleh disentuh script ini. Verifikasi current
> runtime, exact env topology, dan SumoPod state sebelum menjalankan command di
> bawah.
> Lihat [`docs/workspace/INFRASTRUCTURE_CURRENT.md`](../docs/workspace/INFRASTRUCTURE_CURRENT.md).

Master project documentation: [`../README.md`](../README.md). Security dan
deployment boundary:
[`../docs/architecture/SECURITY.md`](../docs/architecture/SECURITY.md) dan
[`../docs/architecture/DEPLOYMENT.md`](../docs/architecture/DEPLOYMENT.md).

Status di atas berasal dari evidence owner; Git sendiri tidak dapat membuktikan
runtime production atau isi environment.

Repository-coded target layout (belum otomatis sama dengan live SumoPod):

```text
/root/viralinmas/
├── viralinmas-web/
├── shared/web.env
└── backups/postgres/
```

## Prerequisites

- VPS sekitar 4 GB RAM.
- Python 3.12, Node.js, PM2, Git, curl, PostgreSQL client.
- Repository Web tersedia pada path target dan remote `origin/main` dapat diakses.
- DNS `api.viralinmas.biz.id` mengarah ke VPS; storefront apex dikelola Netlify.
- Database PostgreSQL production untuk Web tersedia.
- Jalankan seluruh script production sebagai `root`.

## Production environment

Salin template env ke path shared:

```bash
install -d -m 700 /root/viralinmas/shared
install -m 600 \
  /root/viralinmas/viralinmas-web/deploy/production-web.env.example \
  /root/viralinmas/shared/web.env
```

Isi semua nilai kosong langsung di VPS. Jangan commit file production tersebut.
File ini dimuat oleh Bash; bungkus nilai yang mengandung spasi atau karakter khusus dengan tanda kutip tunggal.

`DATABASE_URL` wajib menunjuk PostgreSQL production Web. `web.env` juga memuat
nama environment Customer Login Bot yang didokumentasikan dalam template.
`payment.env` tidak dimuat atau divalidasi oleh workflow ini. Environment
frontend publik dikelola terpisah di Netlify.

Jalankan preflight sebelum mengubah service:

```bash
/root/viralinmas/viralinmas-web/deploy/scripts/preflight-production.sh
```

## Nginx and TLS

Current split memakai template
`deploy/nginx/api.viralinmas.biz.id.conf` dan proxy ke `127.0.0.1:8000`.
Konfigurasi apex/`www` dan script setup lama di bawah hanya referensi
reprovisioning legacy; bukan bagian eksekusi `deploy-production.sh`.

Setup pertama membutuhkan email Let's Encrypt:

```bash
CERTBOT_EMAIL=admin@example.com \
  /root/viralinmas/viralinmas-web/deploy/scripts/setup-vps-services.sh
```

Script mempertahankan konfigurasi HTTPS saat route ACME aktif untuk domain apex dan `www`. Jika route tersebut tidak tersedia, termasuk pada sertifikat lama yang belum dikelola konfigurasi ini, script mengaktifkan HTTP bootstrap sebelum meminta sertifikat. Konfigurasi HTTPS production hanya dipasang setelah sertifikat pengganti tervalidasi. Jika sertifikat masih valid dan mencakup kedua domain, tahap penerbitan dilewati.

## Owner authorization gate

The following steps require explicit OWNER production authorization immediately
before execution. Stop if the current VPS topology, shared environment path,
repository revision, database identity, backup destination, or provider setup
differs from the verified contract. Do not infer live state from this file.

Current process map from repository artifacts:

- `viralinmas-api` — PM2 API on `127.0.0.1:8000`, two workers.
- `viralinmas-login-bot` — dedicated PM2 customer-login transport using
  `backend/scripts/run_customer_login_bot.py` and `web.env`.
- `viralinmas-web` — legacy full-VPS PM2 Next.js entry; it is not part of the
  current Netlify production topology.
- `payment-bot` — PM2 process from the separate Payment repository.
- `9router` — current PM2 process managed outside this deployment config.
- PostgreSQL — external/shared database used by Web and Payment.
- Nginx/TLS — reverse proxy `api.viralinmas.biz.id` ke FastAPI.
- Transaction, membership, broadcast, expiry, and monitor workers are **not**
  PM2 entries in the current repository artifact; their enablement is a
  separate readiness decision and must not be assumed from API health.

## Safe production sequence (future, authorized only)

1. **Preflight:** verify exact host, Web path, clean worktree, restricted
   `web.env` permission `600`, required commands, database identity, Customer
   Login Bot identity, and all execution gates. Stop on any mismatch.
2. **Backup:** create a timestamped custom-format PostgreSQL backup before
   changing code or schema. Record the managed key and verify its checksum.
3. **Code release:** fast-forward only to the owner-approved revision after
   recording the current Git revision. Never use a dirty worktree.
4. **Dependencies:** install backend dependencies; stop on any install error.
5. **Revision inspection:** run `alembic current` and `alembic heads`, compare
   the current database revision with the approved release, and stop if the
   revision is unknown or the graph has more than one head.
6. **Migration:** run `alembic upgrade head` only after backup and revision
   review. Never downgrade blindly.
7. **Service start/reload:** start/reload only the approved PM2 process set and
   preserve Telegram execution gates as `false` until separately authorized.
8. **Health:** verify local/public API payload health (including database) and
   the two managed PM2 process states.
9. **Rollback decision:** if health fails, stop traffic changes and
    choose application rollback or an explicit isolated database restore with
    owner approval. Do not improvise a schema downgrade.

## Deploy Web VPS side

```bash
/root/viralinmas/viralinmas-web/deploy/scripts/deploy-production.sh
```

The current script implements the following operations after the owner gate:

1. Memvalidasi VPS, environment, dan koneksi PostgreSQL.
2. Membuat backup PostgreSQL sebelum release code.
3. Memperbarui hanya repository Web dari `origin/main` dengan fast-forward only.
4. Memasang dependency backend.
5. Menjalankan Alembic sampai revision terbaru setelah revision review.
6. Start/reload hanya `viralinmas-api` dan `viralinmas-login-bot` melalui PM2.
7. Memastikan API lokal/publik berstatus `ok` dengan database operasional dan
   kedua proses yang dikelola berjalan.

Script tidak membaca repository/env Payment Bot, tidak menjalankan storage
check Payment Bot, tidak menyentuh `payment-bot` atau `9router`, dan tidak
build/start/reload legacy `viralinmas-web`. Deploy storefront dilakukan melalui
workflow Netlify yang terpisah.

Telegram membership dan broadcast tetap mengikuti execution gate pada environment. Biarkan gate bernilai `false` sampai aksi live memang disetujui.

Jika deployment berhenti sebelum restart PM2, service lama tetap berjalan.
Lokasi backup dicetak sebelum migrasi; restore database harus dilakukan secara
manual dan eksplisit setelah penyebab kegagalan dipahami.

## Rollback dan recovery

- **Web VPS application:** pilih revision Git yang telah diverifikasi, pasang
  dependency backend, lalu reload hanya API/Login Bot setelah health check.
- **Netlify storefront:** rollback melalui workflow deployment Netlify yang
  terpisah; jangan memakai PM2 VPS.
- **Database:** restore backup ke target yang identitasnya diverifikasi; jangan
  menjanjikan downgrade lintas milestone. Migration PAY-023 menolak downgrade
  ketika recipient chat masih ada.
- **Telegram ambiguous delivery:** jangan blind resend; gunakan queue health dan
  manual recovery OWNER yang sudah ada.
- **Payment callback:** DOKU webhook canonical tersedia, tetapi real
  `SUCCESS` → webhook → `PAID` belum terbukti end to end; gap ini tidak boleh
  dilewati dengan status manual.
- **Emergency restore:** source dan target wajib berbeda, target disposable/
  approved, checksum/manifest valid, dan restore result harus PASS sebelum
  service diarahkan kembali.
