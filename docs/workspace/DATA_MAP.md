> **Pembetulan sumber 2026-10-16:** area `/root/viralinmas`, `/root/.9router`, dan nilai DB di bagian bawah adalah **peta VPS lama / riwayat**, bukan topologi VPS sekarang. Dari audit terminal OWNER: production `/srv/viralinmas/production/{payment,media,menfess}`, staging `/srv/viralinmas/staging/{payment,media,menfess,ops}`, data 9Router (satu aplikasi) `/srv/viralinmas/data/9router`, OPS runtime `/opt/viralinmas-ops-staging`, PostgreSQL 16 dengan DB fisik `viralinmas_prod`, `viralinmas_prod_initial`, `viralinmas_media_vip_stage`. Ownership tabel belum dipastikan. Canonical audit terbaru ada di `faiqulhikam07/viralinmas-ops/docs/OPERATIONS.md`. Staging tidak mem-backup DB; backup production manual sementara. Tidak ada alasan membuat DB atau service baru demi dokumentasi.

# VIRALINMAS Data Map

**Status:** Canonical data-boundary map
**Updated:** 2026-10-09

Prinsip utama: **ACCESS bukan PERMISSION**. Dapat melihat suatu file atau
environment tidak berarti boleh membaca, menyalin, mengubah, atau membagikannya.

## Local workspace

`C:\dev-vir` menyimpan source, development files, local dependencies, dan WIP.

| Category | Location | Policy |
|---|---|---|
| Active source | `viralinmas-web`, `payment-bot`, `media-bot`, `menfess`, `autopost-bot`, `viralinmas-ops` | Git per repo; root bukan repo |
| OWNER handbook / cross-project docs | `viralinmas-web\docs\OWNER_HANDBOOK.md` + relevant WEB docs | Non-secret owner-facing documentation home |
| Python environments | Per repo `.venv`/`venv` dan `_venvs` | Local tooling; bukan backup |
| Frontend dependencies | `viralinmas-web\frontend\node_modules` | Rebuildable; bukan backup |
| Web development DB | `viralinmas_dev` menurut local setup docs | Development only; runtime status harus diverifikasi |
| Payment local data | `payment-bot\bot.db` bila ada | Ignored; klasifikasi data sebelum digunakan |
| Media local data | `media-bot\data`, `media-bot\backups` | Ignored; owner/private runtime data |
| Menfess local data | `menfess\.env`, `menfess\data`, `menfess\backups` | Ignored; owner/private runtime data |
| AUTOPOST local data | repo-local `.env` / local DB/runtime files bila ada | Ignored/private; ikuti repo manifest/docs |
| OPS local data | source/test workspace; runtime secret/state tidak dianggap tersedia sebelum setup resmi | Non-secret source only by default |
| AI/editor metadata | `.kilo`, `.vscode` | Local only; bukan continuity source |
| Legacy data | `_archive`, `_backup` | Reference only; sensitive portions harus encrypted/private |

Local workspace bukan long-term backup. WIP penting harus melewati review dan
GitHub checkpoint sebelum berpindah device.

## GitHub

GitHub menyimpan:

- reviewed source code;
- non-secret documentation;
- stable milestones pada `main`;
- reviewable WIP pada feature branch.

GitHub tidak menyimpan:

- actual `.env`;
- production database atau dump;
- Telegram token/session;
- SSH/private key;
- provider credential;
- numeric private identity map;
- recovery codes atau private invite links.

## VPS

VPS menyimpan production runtime, PostgreSQL, restricted environment files,
PM2 processes, Nginx, dan 9Router data.

Current non-secret locations:

| Data | Location |
|---|---|
| Payment runtime | `/root/viralinmas/payment-bot` |
| Payment environment | `/root/viralinmas/shared/payment.env` |
| Payment database | PostgreSQL database `viralinmas_prod` |
| 9Router data | `/root/.9router` |

Environment values, database contents, provider credentials, dan private asset
mapping tetap owner-private. VPS adalah production system, bukan backup.

## Google Drive boundaries

### VIRALINMAS

Untuk workspace/GPT artifacts dan dokumentasi non-secret sesuai kebutuhan.
Folder ini bukan source history dan tidak menggantikan GitHub.

### VIRALINMAS_OWNER

**OWNER PRIVATE.** Digunakan untuk:

- VPS notes yang sensitif;
- recovery material;
- encrypted production backup;
- referensi lokasi credential;
- account inventory;
- private Telegram asset map;
- encrypted Git bundles dan legacy archive.

Jangan menyimpan secret plaintext. Encrypted archive dan password/recovery key
tidak disimpan pada tempat/account yang sama.

Keberadaan, isi, dan freshness kedua area Drive tidak diverifikasi pada task
lokal ini.

## Telegram data boundaries

Repo boleh menyimpan:

- nama variable seperti `OWNER_IDS`, `ADMIN_IDS`, atau channel/group config;
- policy multiple owner/admin;
- behavior authorization generik.

Repo tidak boleh menyimpan:

- numeric private user/chat ID;
- token;
- private invite link;
- account recovery detail;
- private channel/group ownership map.

Bot platform ownership, application authorization, dan asset ownership tidak
boleh disamakan.

## Backup boundary

- Source: GitHub + periodic encrypted Git bundle.
- Database: logical dump terenkripsi dan restore test terpisah.
- VPS config/env: encrypted owner-private backup.
- Offline: encrypted copy yang tidak selalu terhubung.
- Local ignored DB/backups bukan bukti backup yang recoverable.
