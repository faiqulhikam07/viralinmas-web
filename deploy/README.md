# Production deployment

## Target split public-commerce (baru, belum deployed)

Owner menargetkan `viralinmas.biz.id` sebagai public storefront di Netlify dan
`api.viralinmas.biz.id` sebagai FastAPI di VPS. Persiapan terpisah ada di
[`docs/architecture/PUBLIC_COMMERCE_SPLIT.md`](../docs/architecture/PUBLIC_COMMERCE_SPLIT.md),
[`netlify.toml`](../netlify.toml), template Nginx `api.viralinmas.biz.id`, dan
[`split-backend.env.example`](split-backend.env.example).

Bagian runbook di bawah tetap merupakan target legacy/full-VPS same-origin.
Jangan menjalankannya seolah-olah sudah kompatibel atau sudah diterapkan pada
arsitektur split. Tidak ada konfigurasi `router.viralinmas.biz.id`, Payment
Bot, DNS, VPS, atau Netlify yang diubah oleh batch persiapan ini.

> **P14 STATUS: PREPARATION ONLY.** This is an owner runbook for a future
> authorized production action. This batch does not deploy, restart, migrate,
> back up, or connect to production.

> **CURRENT INFRASTRUCTURE REVIEW REQUIRED — DO NOT RUN BLINDLY.** Owner context
> terbaru menempatkan Payment runtime di `/root/viralinmas/payment-bot` dengan
> environment `/root/viralinmas/shared/payment.env`. Script repository masih
> default ke `/root/viralinmas/shared/web.env`. Verifikasi current Web runtime,
> exact env topology, dan SumoPod state sebelum menjalankan command di bawah.
> Lihat [`docs/workspace/INFRASTRUCTURE_CURRENT.md`](../docs/workspace/INFRASTRUCTURE_CURRENT.md).

Master project documentation: [`../README.md`](../README.md). Security dan
deployment boundary:
[`../docs/architecture/SECURITY.md`](../docs/architecture/SECURITY.md) dan
[`../docs/architecture/DEPLOYMENT.md`](../docs/architecture/DEPLOYMENT.md).

Status VPS dan process yang sedang online harus diverifikasi langsung; Git
tidak dapat membuktikan runtime production.

Repository-coded target layout (belum otomatis sama dengan live SumoPod):

```text
/root/viralinmas/
├── payment-bot/
├── viralinmas-web/
├── shared/web.env
└── backups/postgres/
```

## Prerequisites

- VPS sekitar 4 GB RAM.
- Python 3.12, Node.js, npm, PM2, Git, curl, PostgreSQL client.
- Kedua repository tersedia pada path target dan remote `origin/main` dapat diakses.
- DNS `viralinmas.biz.id` dan `www.viralinmas.biz.id` mengarah ke VPS.
- Satu database PostgreSQL production digunakan oleh web dan bot.
- Jalankan seluruh script production sebagai `root`.

## Production environment

Salin template env ke path shared:

```bash
install -d -m 700 /root/viralinmas/shared
install -m 600 \
  /root/viralinmas/viralinmas-web/deploy/production-web.env.example \
  /root/viralinmas/shared/web.env
install -m 600 \
  /root/viralinmas/viralinmas-web/deploy/production-payment.env.example \
  /root/viralinmas/shared/payment.env
```

Isi semua nilai kosong langsung di VPS. Jangan commit file production tersebut.
File ini dimuat oleh Bash; bungkus nilai yang mengandung spasi atau karakter khusus dengan tanda kutip tunggal.

`DATABASE_URL`, `PAYMENT_DATABASE_URL`, dan `SHARED_DATABASE_URL` wajib menunjuk database PostgreSQL yang sama. Gunakan `/api/v1` untuk `NEXT_PUBLIC_API_BASE_URL` agar browser memakai reverse proxy HTTPS pada domain yang sama.

Isi token bot pada `TOKEN`. `TELEGRAM_PAYMENT_BOT_TOKEN` boleh dibiarkan kosong agar memakai `TOKEN`, atau diisi dengan nilai yang sama.

Jalankan preflight sebelum mengubah service:

```bash
/root/viralinmas/viralinmas-web/deploy/scripts/preflight-production.sh
```

## Nginx and TLS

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
- `viralinmas-web` — PM2 Next.js production server on `127.0.0.1:3000`.
- `payment-bot` — PM2 process from the separate Payment repository.
- PostgreSQL — external/shared database used by Web and Payment.
- Nginx/TLS — reverse proxy for the public domain.
- Transaction, membership, broadcast, expiry, and monitor workers are **not**
  PM2 entries in the current repository artifact; their enablement is a
  separate readiness decision and must not be assumed from API health.

## Safe production sequence (future, authorized only)

1. **Preflight:** verify exact host, paths, clean worktrees, restricted env
   permission `600`, required commands, database identity, bot identity, and
   all execution gates. Stop on any mismatch.
2. **Backup:** create a timestamped custom-format PostgreSQL backup before
   changing code or schema. Record the managed key and verify its checksum.
3. **Code release:** fast-forward only to the owner-approved revision after
   recording the current Git revision. Never use a dirty worktree.
4. **Dependencies/build:** install locked dependencies and build the frontend;
   stop on any install, lint, or build error.
5. **Revision inspection:** run `alembic current` and `alembic heads`, compare
   the current database revision with the approved release, and stop if the
   revision is unknown or the graph has more than one head.
6. **Migration:** run `alembic upgrade head` only after backup and revision
   review. Never downgrade blindly.
7. **Service start/reload:** start/reload only the approved PM2 process set and
   preserve Telegram execution gates as `false` until separately authorized.
8. **Health:** verify API payload health (including database), frontend local
   response, PM2 process state, and public reverse-proxy health.
9. **Smoke:** perform read-only login/navigation and Payment control-plane
   smoke checks with an authorized account; do not send Telegram/payment data.
10. **Rollback decision:** if health or smoke fails, stop traffic changes and
    choose application rollback or an explicit isolated database restore with
    owner approval. Do not improvise a schema downgrade.

## Deploy web and bot

```bash
/root/viralinmas/viralinmas-web/deploy/scripts/deploy-production.sh
```

The current script implements the following operations after the owner gate:

1. Memvalidasi VPS, environment, dan koneksi PostgreSQL.
2. Membuat backup PostgreSQL sebelum release code.
3. Memperbarui kedua repository dari `origin/main` dengan fast-forward only.
4. Memasang dependency backend dan bot.
5. Menjalankan storage compatibility check Payment Bot.
6. Menjalankan Alembic sampai revision terbaru setelah revision review.
7. Membangun frontend dengan API same-origin.
8. Start/reload API, frontend, dan payment bot melalui PM2.
9. Memastikan API lokal/publik berstatus `ok` dengan database operasional,
   frontend lokal merespons, dan proses bot berjalan.

Telegram membership dan broadcast tetap mengikuti execution gate pada environment. Biarkan gate bernilai `false` sampai aksi live memang disetujui.

Jika deployment berhenti sebelum restart PM2, service lama tetap berjalan.
Lokasi backup dicetak sebelum migrasi; restore database harus dilakukan secara
manual dan eksplisit setelah penyebab kegagalan dipahami.

## Rollback dan recovery

- **Application/frontend:** pilih revision Git yang telah diverifikasi, pasang
  dependency/build ulang, lalu reload process terkait setelah health check.
- **Database:** restore backup ke target yang identitasnya diverifikasi; jangan
  menjanjikan downgrade lintas milestone. Migration PAY-023 menolak downgrade
  ketika recipient chat masih ada.
- **Telegram ambiguous delivery:** jangan blind resend; gunakan queue health dan
  manual recovery OWNER yang sudah ada.
- **Payment callback:** belum ada provider production/webhook canonical; gate
  ini tetap BLOCKED dan tidak boleh dilewati dengan status manual.
- **Emergency restore:** source dan target wajib berbeda, target disposable/
  approved, checksum/manifest valid, dan restore result harus PASS sebelum
  service diarahkan kembali.
