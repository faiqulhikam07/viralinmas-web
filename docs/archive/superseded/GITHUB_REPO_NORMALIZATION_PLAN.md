# VIRALINMAS GitHub Repository Normalization Plan

Tanggal audit read-only: 11 September 2026

## Temuan

`gh auth status` melaporkan credential default akun `viralinmas` tidak valid.
Namun listing repository read-only berhasil dan menemukan:

- `faiqulhikam07/bot-payment` — PRIVATE, default branch `main`;
- `faiqulhikam07/fq2022_04546046` — PUBLIC, tidak diklasifikasikan sebagai
  project VIRALINMAS aktif;
- `viralinmas/viralinmas-web` — PRIVATE, default branch `main`;
- `viralinmas/payment-bot` — PRIVATE, default branch `main`;
- `viralinmas/refactor-bot` — PRIVATE, default branch `main`.

Tidak ditemukan `faiqulhikam07/viralinmas-web`,
`faiqulhikam07/payment-bot`, atau `media-bot` pada kedua akun.

## Target normalization

| PROJECT | CURRENT OWNER | CURRENT REPO NAME | TARGET OWNER | TARGET REPO NAME | LOCAL PATH | CURRENT ORIGIN | TARGET ORIGIN | ACTION REQUIRED |
|---|---|---|---|---|---|---|---|---|
| VIRALINMAS Web | `viralinmas` | `viralinmas-web` | `faiqulhikam07` | `viralinmas-web` | `C:\dev-vir\viralinmas-web` | `https://github.com/viralinmas/viralinmas-web.git` | `https://github.com/faiqulhikam07/viralinmas-web.git` | Transfer repository existing ke owner target; jangan membuat duplicate. Setelah transfer, tambahkan akun `viralinmas` sebagai collaborator dan update origin lokal. |
| Payment Bot canonical | `faiqulhikam07` | `bot-payment` | `faiqulhikam07` | `payment-bot` | `C:\dev-vir\payment-bot` | `https://github.com/faiqulhikam07/bot-payment.git` | `https://github.com/faiqulhikam07/payment-bot.git` | Setelah legacy remote ditandai/direname aman, rename canonical repository dan update origin lokal. |
| Payment Bot legacy | `viralinmas` | `payment-bot` | N/A / archive | Legacy name owner-approved | Local archive | `https://github.com/viralinmas/payment-bot.git` | N/A | Archive atau rename remote legacy terlebih dahulu agar tidak tampil sebagai canonical aktif; jangan delete sebelum owner memastikan history aman. |
| Legacy reference | `viralinmas` | `refactor-bot` | N/A / archive | N/A | Local archive | `https://github.com/viralinmas/refactor-bot.git` | N/A | Archive remote setelah owner review; tidak menjadi project aktif. |
| Media Bot | NOT FOUND | NOT FOUND | `faiqulhikam07` | `media-bot` | Belum ada | Belum ada | `https://github.com/faiqulhikam07/media-bot.git` | Jangan membuat repo sebelum source Media Bot ditemukan dan diaudit. |

## Urutan aman yang direkomendasikan

1. Pulihkan autentikasi GitHub owner dan pastikan kedua akun memiliki akses yang
   diperlukan; jangan menampilkan token.
2. Tentukan nama archive untuk `viralinmas/payment-bot`, lalu rename/archive
   remote legacy tanpa menghapus history.
3. Rename `faiqulhikam07/bot-payment` menjadi
   `faiqulhikam07/payment-bot` dan update origin canonical lokal.
4. Transfer repository Web existing ke `faiqulhikam07/viralinmas-web`; jangan
   membuat repo Web kedua.
5. Tambahkan/pertahankan `viralinmas` sebagai collaborator pada dua canonical
   repo dan verifikasi permission least-privilege.
6. Update origin lokal dan dokumentasi hanya setelah setiap remote mutation
   berhasil diverifikasi.
7. Buat `media-bot` hanya setelah source ditemukan dan owner menyetujui audit.

## Tidak dilakukan

Tidak ada rename, transfer, delete, archive remote, collaborator change,
visibility change, commit, atau push.
