# VIRALINMAS Agent Rules

Hard rules untuk setiap agent/AI yang bekerja di repository ini. Tutorial
setup ada di [docs/tools-owner/START_HERE.md](docs/tools-owner/START_HERE.md);
workflow AI canonical ada di
[docs/tools-owner/AI_OPERATING_RULES.md](docs/tools-owner/AI_OPERATING_RULES.md).

## Source of truth

Saat informasi konflik, urutan kebenaran:

1. Keputusan owner terbaru yang eksplisit.
2. Repo, branch, dan Git state aktual.
3. Source dan automated tests untuk fakta implementasi.
4. `docs/CURRENT_TASK.md` — persistent current checkpoint repo ini + mapped Notion Task ID bila ada.
5. Canonical PRD, Checklist, Architecture, dan Decisions.
6. Dokumen historis hanya evidence; bukan policy aktif.

Tanpa evidence: tulis `UNVERIFIED` / `TODO: NEED TO VERIFY`. Jangan menebak.

## Task sync — Notion ↔ GitHub

- OWNER adalah satu-satunya pihak yang membuat/mengubah task.
- Notion `Tugas` adalah owner-facing task inbox/dashboard; pertahankan stable Task ID `VIR-...` saat task yang sama dimirror ke GitHub.
- WEB tetap memakai `docs/CURRENT_TASK.md` sebagai canonical task/status file; **jangan hapus file ini ketika tidak ada active task**. Tulis `TASK: None active` / `NO ACTIVE TASK` sesuai format repo.
- Notion `Belum dimulai` / `Berikutnya` adalah planning only dan tidak mengaktifkan implementasi.
- Notion `Sedang berlangsung` atau instruksi OWNER terbaru yang eksplisit dapat mengaktifkan task setelah dibandingkan dengan current repo state.
- Evidence GitHub yang jelas dapat memperbarui Task ID Notion yang sama.
- Jika Notion ↔ GitHub berbeda secara material, laporkan **TASK CONFLICT — OWNER DECISION REQUIRED**; jangan last-write-wins.
- Jangan buat task baru dari PRD, Checklist, TODO, audit/history, atau observasi agent.

## Hard safety rules

- Jangan expose/commit env asli, token, password, key, cookie, Telegram
  session, dump database, recovery data, atau data user.
- Jangan sentuh production DB, live Telegram/payment, VPS, migration, deploy,
  atau destructive action tanpa exact owner authorization.
- Jangan reset/clean/overwrite/discard WIP lokal.
- Satu writer per file/domain.
- Jangan claim success tanpa evidence dari environment yang sesuai.
- Stop dan eskalasi bila contract/authority/data-safety ambigu.

## Git workflow — owner decision

Workflow aktif repo ini adalah **branch task → automated test/CI → merge main** untuk scope yang sudah mendapat standing authorization owner.

- Setiap task coding/dokumentasi tetap wajib memakai **branch task non-main** terlebih dahulu.
- GPT Chat/agent yang sudah diberi izin GitHub oleh owner boleh membuat, mengubah, commit, push, dan setelah gate PASS melakukan fast-forward merge branch task ke `main` bila scope tersebut sudah mendapat standing authorization owner.
- Standing authorization aktif per 2026-10-03 untuk menyelesaikan **Auth/Security Web** sampai checklist Auth selesai pada level code/automated verification; tidak perlu meminta approval merge per branch lagi selama scope tetap Auth/Security yang disepakati.
- PR tidak wajib. Jangan membuat PR kecuali owner meminta.
- Jangan merge branch yang CI/test-nya gagal, masih ambigu, memperlebar scope, atau membutuhkan keputusan owner baru.
- Tag, release, force-push, rewrite history, production deploy/migration, live provider action, dan destructive action tetap membutuhkan persetujuan owner eksplisit.
- Jika bekerja lokal: jangan `git add .`; stage path-spesifik.
- Branch gagal/eksperimen boleh ditinggal sebagai checkpoint; jangan rusak `main` untuk menyelamatkan WIP.

## Password & credential handling — owner decision

Aturan ini membedakan **credential DEV/test** dengan **password OWNER untuk re-auth aplikasi**:

### DEV/test credential

- Inspect environment dulu sebelum meminta owner setup apa pun.
- Jika resource khusus DEV yang dibutuhkan sudah ada dan sehat, pakai ulang.
- Jika belum ada, provision resource khusus DEV/test yang aman bila bisa dilakukan agent/executor.
- Jangan membuat owner berulang kali mengurus password, database, role, service, atau test identity untuk kebutuhan development rutin.
- Agent boleh membuat credential **khusus DEV/test** yang baru bila memang diperlukan, tetapi nilainya tidak boleh dicommit, ditulis ke docs, atau ditampilkan di report/chat.
- Jangan meminta owner menempelkan password/secret ke chat jika resource/env lokal yang sudah ada dapat dipakai tanpa mengekspos secret.
- Jangan memakai credential production untuk DEV.
- Report hanya identifier non-secret seperti service, host, port, role/database name, dan apakah resource direuse atau dibuat.

### Password OWNER / re-auth aplikasi

- Password OWNER adalah secret; jangan log, echo, simpan ke audit, commit, screenshot, atau dokumentasi.
- Untuk aksi sensitif yang sudah dikontrak sebagai re-auth, backend wajib memverifikasi **fresh OWNER password**; session aktif saja tidak menggantikan re-auth tersebut.
- Jika contract anti-probing berlaku, verifikasi re-auth dilakukan **sebelum target lookup** agar keberadaan target tidak bocor lewat response berbeda.
- UI hanya boleh memakai password untuk konfirmasi aksi sensitif yang sedang dilakukan dan harus mengosongkan field setelah aksi selesai/gagal sesuai flow.
- Jangan membuat bypass/hardcode/default password untuk melewati re-auth.
- Jangan memperluas klaim: hanya endpoint/aksi yang memang sudah diimplementasikan dan dites yang boleh disebut dilindungi fresh re-auth.

### Production / provider credential

- Jangan membuat, mengganti, rotate, membaca, atau mengubah credential production/external provider tanpa izin owner yang eksplisit.
- Jangan pindahkan secret production ke repo, docs, CI log, issue, atau report.

## DEV environment — owner decision

Untuk semua coding/testing lokal, termasuk fresh PC, warnet, atau laptop pinjaman:

- Untuk PostgreSQL test, utamakan disposable database pada existing DEV PostgreSQL server daripada spawn postmaster/server baru tanpa alasan teknis.
- Jangan sentuh `viralinmas_dev` secara destruktif untuk disposable test.
- Jangan edit `pg_hba.conf`, service config, atau restart PostgreSQL hanya karena test butuh DB; lakukan hanya bila ada evidence existing DEV service memang rusak.
- Owner baru perlu dilibatkan bila memang butuh keputusan/izin: production, destructive non-disposable action, external provider/account, atau security-sensitive choice yang tidak bisa ditentukan aman.

Intinya: selama scope masih DEV, **cek dulu → reuse kalau ada → buat khusus DEV/test kalau belum ada**. Jangan melempar routine bootstrap/credential administration ke owner bila executor bisa menanganinya dengan aman.

## Scope

- Smallest coherent feature slice; jangan broaden scope.
- Preserve existing behavior dan public/shared contracts.
- Framework/dependency/schema/architecture besar butuh owner approval.
- Shared PostgreSQL changes lewat Alembic di repo ini + compatibility check
  Payment Bot.
- Automated testing semaksimal mungkin (unit/integration, mock/fake, disposable
  PG, lint/build). Untuk fase Auth/Security yang mendapat standing authorization 2026-10-03, manual test owner **ditunda sampai seluruh Auth selesai**; jangan menghambat batch individual hanya karena belum ada manual owner test.
- Pada checkpoint akhir Auth, kumpulkan seluruh manual verification yang benar-benar tidak dapat diotomasi dan tulis `BUTUH TEST OWNER: YA` + alasan; selain itu `TIDAK`.
- Telegram live bukan gate rutin; gunakan mock/fake/staging (policy lengkap di
  AI_OPERATING_RULES).

## Critical shared contracts

- Web dan Payment production memakai satu PostgreSQL contract.
- Entitlement aktif hanya jika status active dan expiry null/future.
- Package duration null = lifetime; finite duration 1–3650 hari.
- Broadcast tetap `planned` sampai OWNER dispatch eksplisit.
- HTTP 429 boleh dijadwalkan retry; timeout/network ambiguity tidak boleh
  memicu automatic blind resend.

## Start of task

Read-only:

```powershell
git status --short; git branch --show-current; git log -1 --oneline; git remote -v
```

Lalu baca AGENTS, CURRENT_TASK, task Notion repo target bila relevan, docs yang relevan, dan source/test dalam scope.

## Validation baseline

Command lengkap ada di [START_HERE #4 READY CHECK](docs/tools-owner/START_HERE.md#4-ready-check---satu-blok):
backend `pytest -q` + `alembic check`; frontend `npm run lint` + `npm run build`.
Jalankan targeted test dulu, regression sesuai risiko. Jangan melemahkan test
agar perilaku salah lolos.

## Documentation ownership

- Canonical task/status: `docs/CURRENT_TASK.md` — persistent; jangan dihapus ketika idle.
- Portfolio: Master Checklist; product: Master PRD.
- Stable/merged milestone: root CHANGELOG.
- Decisions: `docs/project/DECISIONS.md`.
- Owner command/tutorial: `docs/tools-owner/START_HERE.md`.
- README = peta singkat, bukan status log.
- Dokumen historis/audit bukan policy aktif.

## Staging handoff — owner operated

OWNER menjalankan command VPS sendiri kecuali ada izin eksplisit yang berbeda.

- Setelah implementation task merged/tested dan siap staging, executor wajib memberi **satu blok command `bash`** yang copy-paste-safe untuk OWNER jalankan.
- Executor/AI tidak login atau memutasi VPS tanpa izin OWNER eksplisit.
- Staging WEB harus checkout/environment/process terisolasi di luar `/root/viralinmas/`.
- `/root/viralinmas/viralinmas-web` adalah protected production path, bukan staging.
- WEB staging path/service saat ini **STAGING PATH UNVERIFIED**. Jangan menebak; lakukan preflight/provisioning aman dulu saat OWNER memulai staging.

## Production

Production deployment dilakukan manusia berizin setelah verifikasi path/env,
backup, preflight, dan migration review. Jangan melemahkan execution gates,
permission checks, recipient isolation, atau rollback requirements.
