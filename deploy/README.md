# Production deployment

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

Salin `deploy/production.env.example` ke path shared:

```bash
install -d -m 700 /root/viralinmas/shared
install -m 600 \
  /root/viralinmas/viralinmas-web/deploy/production.env.example \
  /root/viralinmas/shared/web.env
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

## Deploy web and bot

```bash
/root/viralinmas/viralinmas-web/deploy/scripts/deploy-production.sh
```

Urutan deployment:

1. Memvalidasi VPS, environment, dan koneksi PostgreSQL.
2. Memperbarui kedua repository dari `origin/main` dengan fast-forward only.
3. Memasang dependency backend dan bot.
4. Membuat backup PostgreSQL.
5. Menjalankan Alembic sampai revision terbaru.
6. Membangun frontend dengan API same-origin.
7. Start/reload API, frontend, dan payment bot melalui PM2.
8. Memastikan API lokal/publik berstatus `ok` dengan database operasional, frontend lokal merespons, dan proses bot berjalan.

Telegram membership dan broadcast tetap mengikuti execution gate pada environment. Biarkan gate bernilai `false` sampai aksi live memang disetujui.

Jika deployment berhenti sebelum restart PM2, service lama tetap berjalan. Lokasi backup dicetak sebelum migrasi; restore database harus dilakukan secara manual dan eksplisit setelah penyebab kegagalan dipahami.
