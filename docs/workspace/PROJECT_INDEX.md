# VIRALINMAS Project Index

**Status:** Canonical portfolio index
**Updated:** 2026-09-15

Dokumen ini menjawab: project apa saja yang aktif, lokasinya, dan fungsinya.
Status implementasi portfolio berada di
[`VIRALINMAS_MASTER_CHECKLIST.md`](../prd/VIRALINMAS_MASTER_CHECKLIST.md).
Task aktif setiap repo hanya berada di `docs/CURRENT_TASK.md` repo tersebut.

## Active repositories

| Project | Purpose | Local | GitHub | Stable branch |
|---|---|---|---|---|
| VIRALINMAS Web | FastAPI + Next.js control plane, shared PostgreSQL schema, Telegram workers, dan deployment authority | `C:\dev-vir\viralinmas-web` | `faiqulhikam07/viralinmas-web` | `main` |
| Payment Bot | Telegram payment, VIP/membership, access provisioning, recovery, blocklist, dan expiry reminder | `C:\dev-vir\payment-bot` | `faiqulhikam07/payment-bot` | `main` |
| Media Bot | Telegram media upload/delivery, deep-link, force-subscribe, broadcast, scheduler, dan backup SQLite | `C:\dev-vir\media-bot` | `faiqulhikam07/media-bot` | `main` |
| Menfess Bot | Anonymous menfess, moderation, coin/topup, broadcast, scheduler, dan optional webhook | `C:\dev-vir\menfess` | `faiqulhikam07/menfess-bot` | `main` |

GitHub URLs berasal dari local Git configuration. Status GitHub live harus
diverifikasi melalui remote/network saat memang diperlukan.

## Repository boundaries

### viralinmas-web

- Memiliki Master PRD dan Master Checklist portfolio.
- Menjadi authority untuk shared PostgreSQL model dan Alembic migration.
- Menyimpan runbook deployment Web + Payment.
- Tidak menjadi storage token, production environment, database dump, atau
  account-recovery data.

### payment-bot

- Menjadi runtime Telegram Payment yang terpisah dari Web.
- Menggunakan shared PostgreSQL pada production.
- SQLite tetap local/legacy compatibility, bukan production authority.
- Perubahan shared schema dibuat di Web, bukan melalui migration independen bot.

### media-bot

- Memiliki runtime dan SQLite sendiri.
- Belum menjadi bagian dari production runtime baru pada SumoPod dalam
  checkpoint dokumentasi ini.
- Integrasi/failover owner berikutnya harus tetap config-driven dan tidak
  mengganti bot hanya karena account operator sementara tidak dapat diakses.

### menfess

- Memiliki runtime dan database sendiri.
- M01A masih local WIP pada saat normalisasi ini.
- Belum menjadi bagian dari production runtime baru pada SumoPod dalam
  checkpoint dokumentasi ini.

## Local support folders

| Path | Purpose | Authority |
|---|---|---|
| `C:\dev-vir\_archive` | Legacy snapshots, rehearsal data, prototype, historical Git | Reference only; sensitive portions owner-private |
| `C:\dev-vir\_backup` | Rejected/historical recovery source | Reference only |
| `C:\dev-vir\_venvs` | Isolated validation environments | Disposable local tooling after owner review |
| `C:\dev-vir\.kilo` | Local AI/session metadata | Local only; not project continuity |
| `C:\dev-vir\.vscode` | Local workspace/editor integration | Local only |
| `C:\dev-vir\RUN-9ROUTER.cmd` | Historical/local fallback helper | Not current production topology |

## Telegram ownership boundaries

Tiga hal berikut berbeda dan tidak boleh disamakan:

1. **Bot platform ownership** — account yang memiliki bot pada platform.
2. **Application owner/admin** — ID yang diberi hak oleh aplikasi melalui
   environment/config seperti `OWNER_IDS` atau `ADMIN_IDS`.
3. **Channel/group ownership** — account yang mengontrol asset Telegram tempat
   bot beroperasi.

Repo hanya menyimpan policy generik. Handle private, numeric user/chat ID,
token, private invite link, dan recovery detail berada di owner-private storage.

## Documentation entry points

| Need | Canonical document |
|---|---|
| Product contract | `docs/prd/VIRALINMAS_MASTER_PRD.md` |
| Portfolio status | `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` |
| Current infrastructure | `docs/workspace/INFRASTRUCTURE_CURRENT.md` |
| Data locations | `docs/workspace/DATA_MAP.md` |
| Fresh PC/warnet | `docs/tools-owner/START_HERE.md` |
| Daily work | `docs/tools-owner/DAILY_WORKFLOW.md` |
| AI roles/safety | `docs/tools-owner/AI_OPERATING_RULES.md` |
| Active repo task | `<repo>/docs/CURRENT_TASK.md` |
