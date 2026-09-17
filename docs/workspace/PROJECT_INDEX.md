# Project Index (workspace)

README adalah peta utama project. File ini hanya menyimpan info workspace yang
tidak ada di README: daftar repo lengkap, folder support lokal, dan boundary
ownership Telegram.

## Active repositories

| Project | Purpose | Local | GitHub | Stable branch |
|---|---|---|---|---|
| VIRALINMAS Web | Control plane, shared PostgreSQL schema (Alembic authority), workers, deployment authority | `C:\dev-vir\viralinmas-web` | `faiqulhikam07/viralinmas-web` | `main` |
| Payment Bot | Telegram payment, VIP/membership, provisioning, recovery, expiry reminder | `C:\dev-vir\payment-bot` | `faiqulhikam07/payment-bot` | `main` |
| Media Bot | Telegram media upload/delivery, deep-link, force-subscribe, broadcast | `C:\dev-vir\media-bot` | `faiqulhikam07/media-bot` | `main` |
| Menfess Bot | Anonymous menfess, moderation, coin/topup, broadcast, scheduler | `C:\dev-vir\menfess` | `faiqulhikam07/menfess-bot` | `main` |

GitHub URLs berasal dari local Git configuration; status live diverifikasi via
remote saat dibutuhkan.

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
