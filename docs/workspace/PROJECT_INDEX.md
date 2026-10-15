# Project Index (workspace)

README adalah peta utama project. File ini hanya menyimpan info workspace yang
tidak ada di README: daftar repo lengkap, folder support lokal, dan boundary
ownership Telegram.

## Repository source utama — akun `faiqulhikam07`

| Project | Local di `C:\\dev-vir` | Keterangan |
|---|---|---|
| WEB NEXT | `viralinmas-web-next` | Fokus pengembangan WEB baru; database milik WEB |
| WEB lama | `viralinmas-web` | Sistem lama aktif, referensi fitur dan rollback; bukan target refactor |
| PAYMENT | `payment-bot` | Bot payment, VIP, entitlement |
| MEDIA | `media-bot` | Bot pengiriman media |
| MENFESS | `menfess` | Repo GitHub `menfess-bot` |
| AUTOPOST | `autopost-bot` | Scheduler/autopost |
| OPS | `viralinmas-ops` | Kendali/audit operasi; VPS staging live diaudit 2026-10-16 |

Semua repository ada di `https://github.com/faiqulhikam07/<nama-repo>` (MENFESS menggunakan nama remote di atas). `viralinmas7` **bukan source alternatif**; itu akun runner cadangan. Notion diparkir; pusat dokumen teknis ada di GitHub masing-masing.

## Local support folders

| Path | Purpose | Authority |
|---|---|---|
| `C:\dev-vir\_archive` | Legacy snapshots, rehearsal data, historical Git | Reference only; sensitive portions owner-private |
| `C:\dev-vir\_backup` | Rejected/historical recovery source | Reference only |
| `C:\dev-vir\_venvs` | Isolated validation environments | Disposable local tooling after owner review |
| `C:\dev-vir\.kilo` | Local AI/session metadata | Local only; not project continuity |
| `C:\dev-vir\.vscode` | Local workspace/editor integration | Local only |
| `C:\dev-vir\RUN-9ROUTER.cmd` | Historical/local fallback helper | Not current production topology |

## Telegram ownership boundaries

Tiga hal berbeda dan tidak boleh disamakan:

1. **Bot platform ownership** — account pemilik bot di platform.
2. **Application owner/admin** — ID yang diberi hak aplikasi via config
   (`OWNER_IDS` / `ADMIN_IDS`).
3. **Channel/group ownership** — account pengontrol asset Telegram.

Repo hanya menyimpan policy generik. Handle private, numeric ID, token, invite
link, dan recovery detail berada di owner-private storage.
