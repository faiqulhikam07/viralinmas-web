# VIRALINMAS VPS Naming Migration Plan

Status: PLAN ONLY — BELUM DIEKSEKUSI
Tanggal: 11 September 2026

## Baseline diketahui

- Current runtime: `/root/viralinmas/payment-next`
- Target runtime: `/root/viralinmas/payment-bot`
- PM2 process name: `payment-bot`
- Production commit: `9e0047ef977a1e908da96a6cd6a94c1abdfc1a43`
- Status terakhir: ONLINE/stable setelah smoke baseline
- Telegram user-facing smoke final: menunggu konfirmasi owner

## Preconditions

1. Owner menyetujui maintenance window dan memiliki backup/rollback access.
2. GitHub canonical sudah direname atau owner memutuskan origin sementara yang
   tetap valid.
3. Verifikasi read-only current PM2 process, cwd, script path, HEAD, origin,
   uptime/restart counter, dan log baseline. Jangan mencetak environment.
4. Pastikan target `/root/viralinmas/payment-bot` belum ada atau kosong.
5. Catat apakah `.env` adalah symlink dan catat target symlink tanpa membaca
   atau mencetak isi file.
6. Pastikan working tree production bersih dan HEAD tetap `9e0047e`, kecuali
   owner secara eksplisit menyetujui release baru.

## Planned migration

1. Stop hanya PM2 process `payment-bot`.
2. Rename direktori pada filesystem yang sama:
   `/root/viralinmas/payment-next` menjadi
   `/root/viralinmas/payment-bot`. Jangan copy-delete bila atomic rename tersedia.
3. Verifikasi `.env` symlink tetap menunjuk target yang benar. Bila symlink perlu
   dibuat ulang, gunakan target yang sudah dicatat dan pertahankan permission;
   jangan menyalin secret ke command history atau dokumen.
4. Update PM2 definition sehingga:
   - `name`: `payment-bot`;
   - `cwd`: `/root/viralinmas/payment-bot`;
   - `script`: `.venv/bin/python`;
   - `args`: `main.py`.
5. Update Git origin menjadi target GitHub hanya setelah remote rename selesai.
   Bila remote belum direname, pertahankan origin current dan catat status
   sementara.
6. Jalankan preflight storage production dari direktori baru dengan backend
   PostgreSQL dan mode `--require-postgres`. Jangan menampilkan database URL.
7. Jalankan query read-only package visibility dan pastikan contract
   `vip_packages.is_visible` tetap integer `0`/`1`; bandingkan visible count
   dengan baseline yang disetujui.
8. Start/reload hanya app `payment-bot` dari PM2 ecosystem yang sudah memakai
   cwd baru dan `--update-env` bila diperlukan.
9. Verifikasi PM2 online, cwd/script path baru, uptime meningkat, restart tidak
   berulang, dan tidak ada error baru sejak timestamp start.
10. Jalankan smoke Telegram user-facing yang disetujui owner. Jangan menandai
    production verified sebelum owner mengonfirmasi hasilnya.
11. Jalankan `pm2 save` hanya setelah seluruh gate lulus.

## Validation gates

- PM2: process `payment-bot` ONLINE dan memakai cwd target.
- Git: HEAD sesuai release yang disetujui dan origin sesuai status GitHub aktual.
- Storage: production backend PostgreSQL, shared database contract tetap sama.
- Package query: PASS dengan integer visibility semantics.
- Persistence: zero-byte guard tetap aktif; tidak ada corrupt startup loop.
- Handler: update tanpa message tidak menghasilkan error baru.
- Telegram: smoke user-facing dikonfirmasi owner.
- Logs: tidak ada error baru setelah cutover.

## Rollback

1. Stop process `payment-bot` jika validation gagal.
2. Rename `/root/viralinmas/payment-bot` kembali menjadi
   `/root/viralinmas/payment-next`.
3. Pulihkan PM2 cwd/script path lama dan origin lama bila sempat diubah.
4. Pastikan `.env` symlink kembali persis seperti baseline tanpa membuka isinya.
5. Start process dari path lama, verifikasi HEAD `9e0047e`, package query, PM2,
   log, dan smoke yang aman.
6. `pm2 save` hanya setelah rollback stabil.
7. Catat incident; jangan melakukan database rollback karena rencana rename ini
   tidak mencakup schema atau data mutation.

## Explicit exclusions

Plan ini tidak mengizinkan SSH otomatis, deploy, restart, database write,
GitHub mutation, token access, atau Telegram live action tanpa checkpoint owner.
