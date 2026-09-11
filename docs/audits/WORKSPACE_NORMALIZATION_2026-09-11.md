# Workspace Normalization Audit — 2026-09-11

## Scope

Normalisasi nama project lokal di `C:\dev-vir`, audit read-only repository
GitHub terkait, dan penyusunan rencana rename path VPS tanpa akses production.

## Hasil lokal

- Canonical Payment dipindahkan dari `payment-next` menjadi `payment-bot`.
- Canonical Payment tetap pada branch `feat/postgres-storage-cutover`, HEAD
  `b2f2fc3c6d5cca8d6f32930a5ae3a8fc16de6eaf`, dengan history `9e0047e`.
- Legacy Payment `c8f2ce1` dan legacy reference `2b46136` dipindahkan ke
  `_archive/2026-09-11-normalization/`; seluruh `.git` dan perubahan README owner
  dipertahankan.
- Active VS Code workspace hanya memuat `viralinmas-web` dan `payment-bot`.
- `media-bot` tidak dibuat karena source belum ditemukan.

## GitHub read-only

Terlihat pada audit:

- `faiqulhikam07/bot-payment` — private, canonical Payment remote saat ini;
- `viralinmas/viralinmas-web` — private, Web remote saat ini;
- `viralinmas/payment-bot` — private, legacy Payment remote;
- `viralinmas/refactor-bot` — private, legacy reference remote.

Target owner/nama belum diterapkan. Tidak ada rename, transfer, collaborator
change, push, atau visibility change.

## Production boundary

Current Payment runtime tetap `/root/viralinmas/payment-next`, PM2
`payment-bot`, commit production `9e0047e`. Target path
`/root/viralinmas/payment-bot` hanya didokumentasikan sebagai migration plan.
Tidak ada SSH, restart, deploy, database write, atau Telegram live action.

## Validation

Payment setelah rename: 79/79 unittest PASS, compileall PASS, dan
`git diff --check` PASS. Syntax PM2 config lulus `node --check`; shell deployment
helper lulus Git Bash `bash -n`. Workspace JSON berhasil diparse dan hanya memuat
dua project aktif.

GitHub/VPS status tidak boleh dinaikkan menjadi migrated atau production
verified sebelum aksi owner dan smoke user-facing selesai.
