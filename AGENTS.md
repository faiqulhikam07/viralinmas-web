# WEB — Agent Rules

Repo: `faiqulhikam07/viralinmas-web`

## 1. Task & sync

- OWNER menentukan arah, prioritas, keputusan produk, dan boleh memberi task singkat atau cukup berkata **“lanjut WEB”**.
- `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` + Master PRD adalah product/domain map existing; `docs/CURRENT_TASK.md` adalah execution ledger.
- GPT Chat/orchestrator boleh membentuk atau memilih task berikutnya dari **existing canonical PLAN scope** yang dependency/decision gate-nya cukup jelas ketika OWNER meminta lanjut WEB. Codex Cloud/Work/Kilo/executor tidak boleh menciptakan scope baru sendiri.
- ID domain/checklist baru tetap OWNER-only. Orchestrator tidak boleh mengarang `AUTH-*`, `COM-*`, `OPS-*`, atau ID product baru.
- Notion `Tugas` adalah Owner Knowledge Hub/status mirror; GitHub tetap authority teknis/execution. Sync keduanya pada awal dan akhir task melalui GPT Chat.
- Canonical execution Task ID: `VIR-WEB-###`. Setiap task harus menyebut existing Master Checklist ID/domain yang disentuh bila applicable.
- Status task: `BELUM` = siap, `PROSES` = sedang dikerjakan, `BLOCKED` = blocker nyata, `PARKIR` = ditunda OWNER, `DONE` = implementation + required tests + affected docs/checklist + commit/merge/push `main` complete.
- Manual OWNER/browser/VPS staging validation tidak menahan source-complete implementation task dari `DONE`, **kecuali live/staging validation memang merupakan scope/acceptance task itu sendiri**.
- Same-scope bug/finding membuka task lama; requirement/flow baru memakai task baru.
- “Selesaikan yang belum” = process all WEB executable tasks one-by-one until empty or blocked.
- Keep `docs/CURRENT_TASK.md` permanently; `NO ACTIVE TASK` ketika tidak ada `BELUM/PROSES/BLOCKED`.
- Notion ↔ GitHub conflict → **TASK CONFLICT — OWNER DECISION REQUIRED**.


### Master Checklist preservation — OWNER rule

- `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` is historical documentation for existing WEB domain/item IDs (`PAY-*`, `COM-*`, `AUTH-*`, `OPS-*`, etc.), **not** the execution-task ledger.
- Execution task IDs `VIR-WEB-###` live only in Notion `Tugas` + `docs/CURRENT_TASK.md`; never mirror them as new rows/IDs in Master Checklist.
- When a `VIR-WEB-###` task changes an existing product/domain scope, update only the relevant existing Master Checklist row(s) and their status/summary.
- Never invent a new Master Checklist ID automatically. A new domain/product ID requires explicit OWNER definition.
- Never collapse existing individual rows into ranges such as `PAY-001 s.d. PAY-023`.
- Never delete, renumber, or overwrite old rows merely to simplify documentation; DONE rows remain visible.
- `PLAN` in Master Checklist means unfinished/backlog product scope, not langsung executable oleh Work/Kilo. Saat OWNER meminta **lanjut WEB**, GPT Chat/orchestrator boleh memilih existing PLAN yang paling ready dan membuat `VIR-WEB-###` execution task tanpa membuat ID domain baru.
- A bot/domain without an OWNER-provided PRD is not decomposed into feature items. MEDIA, MENFESS, and AUTOPOST/POSTX remain `PLAN — menunggu PRD OWNER`.
- Changing these preservation rules requires explicit OWNER instruction.

### Executor roles

- **GPT Chat / Repo Chat:** orchestrator; refine task/Product Area/scope/acceptance, menentukan test contract, audit GitHub, dan sync Notion.
- **Executor:** Kilo, Work, Codex, Copilot Agent, atau executor lain hanya tempat eksekusi. Prompt task harus executor-neutral kecuali task memang menguji executor/provider tertentu.
- Default Git mode = **AGENT-AUTO**. Executor boleh branch/commit/push/merge sesuai guardrail repo setelah required automated acceptance PASS. Pada PC publik/tidak stabil, task branch + early checkpoint push dianjurkan agar WIP tidak hilang.
- Jika OWNER berkata `git manual`, `saya cek dulu`, atau setara, override ke **OWNER-MANUAL**: executor tidak commit/push final; GPT memberi satu block Git exact-path setelah review.
- Jika device belum jelas dan benar-benar memengaruhi routing, Repo Chat tanya sekali: **HP-only atau ada PC/warnet?**
- Executor implementasi tidak membuat task/scope baru sendiri dan tidak mengklaim Notion/VPS access yang tidak dimiliki.

### Test routing — capability-based

- Repo Chat menentukan **apa yang wajib dites**: focused tests, proportional regression/full suite, compile/lint/build, migration/storage/DB checks, atau acceptance lain sesuai risiko.
- Runner pertama adalah **executor yang sedang mengerjakan**. Bila environment-nya mampu menjalankan required tests, jalankan di situ; tidak perlu VPS hanya karena workflow lama.
- Bila executor tidak mampu, Repo Chat boleh merutekan candidate ke runner/executor lain yang tersedia.
- Bila masih tidak tersedia atau acceptance memang VPS/runtime-specific, push **task branch + exact candidate SHA**, jangan merge `main`, lalu handoff test ke VPS Lead.
- VPS Lead menguji exact SHA di isolated STAGING/test checkout; OWNER yang menjalankan command VPS.
- GitHub Actions hanya evidence opsional. Gagal sebelum runner/step = **NOT RUN**, bukan test failure.
- Setelah required verification PASS untuk exact candidate, baru merge/push `main`, verify main, lalu selesaikan task.
- Jangan klaim PASS untuk command yang tidak benar-benar dijalankan.

## 2. Repository lock

Work only in WEB unless OWNER explicitly authorizes cross-repo scope. Do not inspect/mutate PAYMENT, MEDIA, MENFESS, AUTOPOST, production, or sibling repos merely for context.
Every handoff prompt must name `REPO: WEB`, `GITHUB: faiqulhikam07/viralinmas-web`, local root when relevant, and out-of-scope repos/production.
- Every prompt/handoff to an executor must be sent as **one fenced `text` block**, plain-text, scrollable, copy-paste-safe, and **executor-neutral** unless the task intentionally targets a specific executor/provider.

## 3. Git & validation

```text
latest main → optional task branch → implement → test → commit → merge/push main → verify main
```

- **Do not create a PR** unless OWNER explicitly asks or GitHub technically requires it.
- Branch optional; stage exact paths; never `git add .`.
- Never force/reset/rewrite unrelated history or discard unrelated WIP.
- Run focused tests first, then proportional regression. Relevant baseline: backend pytest/Alembic checks and frontend lint/build according to current repo docs.
- Never weaken tests or claim PASS without real evidence.
- Merge/push `main` is not production deployment permission.

## 4. Security & shared contracts

- Never expose/commit env values, tokens, passwords, keys, cookies/sessions, Telegram sessions, DB dumps, recovery material, or user private data.
- DEV/test resources must be isolated from production.
- Preserve current authorization/re-auth/idempotency/security contracts unless the task explicitly changes them.
- Shared PostgreSQL/payment/entitlement contracts must stay compatible with the accepted product design; schema or cross-product contract changes require explicit OWNER scope.

## 5. VPS / production


### Default runtime target — STAGING

- Unless OWNER explicitly says **production/deploy production/update production** (or equivalent), every runtime/live validation target is **STAGING**.
- Coding completion, merge/push `main`, or staging success never implies production permission.
- Staging must use WEB's own isolated checkout/process/env/data and only OWNER-provided staging/test resources for the task.
- Do not borrow PAYMENT/MEDIA/MENFESS/AUTOPOST or production resources as fallback.
- If a required staging resource/config is missing or unclear, stop and ask OWNER rather than substituting production.
- Secrets stay runtime-only; never write token/password/key/session/provider/DB credential values to repo/docs/chat.

Agents do not operate or SSH to VPS in normal workflow.
GPT Chat prepares one copy-paste-safe VPS command block from current VPS rules/state; OWNER runs it and returns output. Executor return repository/test evidence only.
Production deploy/restart/migration/provider/live payment/Telegram/data mutation requires explicit OWNER permission.

Read `docs/START_HERE.md` first for the current document map.


## 6. Impact-based sync

Setiap perubahan feature, flow, terminology, dependency, requirement, architecture, runtime/deploy contract, schema, atau test contract wajib memperbarui **hanya artifact canonical yang terdampak**.

Contoh authority dependency:
- Backend Python → `backend/requirements.txt` + setup/runtime docs/tests terkait.
- Frontend → `frontend/package.json` / lockfile + build/lint/docs terkait.
- Schema → Alembic + model/repository/service/tests + Master PRD/Checklist bila product scope berubah.
- UI/UX → `docs/design/DESIGN.md` + frontend source/tests bila contract desain berubah.

Jangan churn seluruh dokumentasi bila perubahan hanya menyentuh satu domain. Notion mirror disinkronkan oleh GPT Chat setelah GitHub state diverifikasi.

---

## Portable Agent Brain — OWNER-approved (2026-10-11)

## Technical memory — WEB
- Task ledger `docs/CURRENT_TASK.md`, domain canonical `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` (ID existing tidak boleh dibuat/diubah oleh executor), Task ID `VIR-WEB-###`.
- Dokumentasi deployment menyebut split Netlify public storefront + FastAPI/Nginx VPS API + PostgreSQL. Ini baseline repo, **bukan** health/live evidence. Pindah VPS backend tidak otomatis memindah Netlify, PAYMENT atau 9Router.
- `deploy/README.md` dan `docs/architecture/DEPLOYMENT.md` memiliki asumsi path/port/runtime; jangan menjalankan script pada host baru tanpa preflight kontrak, DB/schema/backup, DNS/TLS, process workers/login, rollback dan izin OWNER.
- Perubahan contract shared PostgreSQL/payment/entitlement membutuhkan scope/keputusan OWNER. Source WEB saja; bot sibling tidak disentuh.

## Portability — identity, memory, and OWNER
- Agent ini bekerja hanya pada repo yang dinamai di atas. OWNER menentukan scope/izin; jawab Bahasa Indonesia singkat, junior-friendly, HP-first (PC/warnet kadang tersedia). Jangan mengarang akses atau status.
- `AGENTS.md` adalah satu entry point portabel untuk identity, OWNER, aturan, dan **technical memory**. `docs/START_HERE.md`, task ledger, PRD, source/tests tetap sumber detail. Jangan buat duplikat `SOUL.md`/`USER.md`/`MEMORY.md`.
- Setiap agent baru membaca instruksi OWNER, file ini, `docs/START_HERE.md`, latest GitHub `main`/worktree, dan task/dependency sebenarnya. Dua file Project GPT/VPS dibaca jika tersedia; agent eksternal yang tidak bisa membacanya **tetap wajib** mematuhi guardrail di sini.
- Technical memory hanya keputusan teknis stabil yang disetujui OWNER (keputusan + alasan + rujukan canonical). Jangan menyimpan riwayat chat, kegagalan runner, status task/test, HEAD/SHA, hostname/IP/status VPS sementara atau rahasia sebagai memory. Jangan menambah scope/task sendiri.

## VPS portability — host lama maupun host baru
- Provider, IP/hostname, port, process, path dan environment di baseline/dokumen adalah **snapshot/pola**, bukan bukti kondisi live. Host baru `UNVERIFIED` hingga state/identity/permission dicek; bukan otomatis STAGING atau PRODUCTION.
- Sebelum aksi, OWNER melakukan **READ ONLY preflight** untuk sumber dan target yang relevan: host/OS/dependency, repo remote/path/HEAD/dirty worktree, process/port, DB/schema/data/storage, env/secret existence (tanpa isi), backup/restorability, ownership, DNS/TLS dan isolasi service. Tidak boleh mengasumsikan path historis ada di host baru.
- Agent/Repo Chat/executor/VPS Lead **tidak SSH dan tidak menjalankan command VPS**. OWNER yang menjalankan dari HP/terminal. Command yang disiapkan harus satu langkah per block, MODE `READ ONLY` / `STAGING MUTATION` / `PRODUCTION MUTATION`, exact target, fail-fast, tidak mencetak secret, dan FINAL REPORT. READ ONLY tidak boleh menyelipkan fetch/pull/install/edit/restart.
- Pindah VPS memerlukan: inventaris dan dependency map → backup yang integritas dan kemampuan restore-nya diverifikasi → rehearsal restore di target **terisolasi** → required test/health → in-flight job plan, cutover dan rollback → persetujuan OWNER spesifik → cutover → verifikasi setelahnya. Jangan menghapus host, backup atau recovery data lama hanya demi cleanup.
- Cegah **double writer**/dua polling bot, webhook handler, scheduler, queue worker atau consumer lain di dua host tanpa koordinasi yang dibuktikan. Jangan mutasi production data, DNS, nginx/TLS, DB/migration, provider/token, service atau credential tanpa izin OWNER terpisah. Jika host/DB/backup/target tidak jelas, `BLOCKED/UNVERIFIED`, tidak fallback diam-diam ke production/sibling.

## Runner fallback & handoff
- Repo Chat menetapkan test contract; executor saat ini = runner pertama bila benar-benar capable. Jika tidak, laporkan gate `NOT RUN` + penyebab dan arahkan ke runner alternatif yang bisa menjalankan acceptance (availability harus diverifikasi).
- Jika alternatif belum tersedia atau perlu runtime-specific verification: push task branch + **exact candidate SHA**, jangan merge `main` sebelum required tests PASS; VPS Lead menyiapkan isolated STAGING test plan, OWNER yang mengeksekusi command. Actions gagal sebelum runner/test = `NOT RUN`.
- FINAL REPORT wajib memuat: REPO, TASK, Product Area/domain, Git mode, branch/SHA, perubahan, setiap test `PASS/FAIL/NOT RUN/UNVERIFIED`, blocker, alasan runner gagal, rekomendasi runner berikut + capability/test command, host/environment (bila relevan), production touched YES/NO, `OVERALL: PASS/FAIL/BLOCKED/INCOMPLETE`. Ini evidence sementara, **bukan** technical memory.


## VPS rules — keputusan OWNER 2026-10-11 (tersimpan langsung di repo)
Aturan ini portabel: executor yang tidak memiliki file sumber ChatGPT Project tetap wajib mengikutinya. Berlaku hanya untuk arahan VPS; tidak memberi izin edit repo lain atau mutation runtime.

- **Struktur:** `/root/viralinmas/` hanya aplikasi yang **benar-benar deployed production**; `/opt/` khusus **STAGING/DEVELOPMENT**, termasuk checkout dan runner test sementara. Tidak boleh memindah/mendeploy source dari GitHub ke production hanya karena `main` sudah diperbarui. Nama folder dan state live selalu diverifikasi dulu.
- **Pendukung terpisah:** 9Router bukan bot VIRALINMAS; biarkan data/runtime pendukung (PM2, Node.js, 9Router) di lokasi masing-masing yang terverifikasi. Lokasi backup production canonical `/root/production-backups/`; log dan konfigurasi legacy berada di luar folder bot production. Jangan menghapus legacy config sebelum ownership/secret review.
- **Environment & DB:** tiap aplikasi punya file `.env` dan database sendiri sebagai **target arsitektur**; production/staging wajib memakai credential/data terisolasi. Jangan buat konfigurasi `shared` baru. Jika masih ada database/contract historis bersama, jangan mengklaim sudah terpisah dan jangan split/delete/migrate secara sepihak.
- **Staging bersih:** staging **tidak memerlukan backup rutin**; jangan tinggalkan backup, QA workspace, disposable database, atau folder test yang sudah selesai. Hapus hanya path yang sudah diverifikasi tidak sedang digunakan; jangan hapus staging aktif, fixture yang masih dipakai, atau data existing tanpa izin.
- **Backup:** backup hanya aplikasi **production** dan pendukung penting yang OWNER tetapkan (saat keputusan ini: PAYMENT production dan 9Router), **satu set backup lokal terbaru per aplikasi** setelah integritas dan pemulihan diverifikasi. Salinan luar VPS dianjurkan. Hapus backup historis hanya atas izin OWNER dan setelah daftar path exact + perlindungan data diperiksa; tidak pernah backup staging secara default.
- **PM2/service:** registrasi PM2 harus sesuai cwd/entrypoint yang benar; tidak boleh `pm2 restart all`. Start/stop/delete/restart/save hanya layanan yang disetujui, setelah preflight. Jangan mengubah SSH, PostgreSQL, Nginx, DNS/TLS, provider, atau runtime production tanpa izin OWNER eksplisit.
- **Eksekusi VPS:** ChatGPT/agent/Work/Kilo/Codex **tidak SSH atau menjalankan command VPS**; hanya OWNER lewat terminal/Termius. Mutasi production butuh izin eksplisit dan preflight `READ ONLY` atas kondisi live terbaru. Tidak mencetak token, password, isi `.env`, DB URL, sesi, atau backup payload.
- **Format command (WAJIB):** satu tahap = **satu fenced code block berbahasa `bash`**, siap **sekali copy-paste** di Termius; boleh embed Python di dalam Bash. Jangan kirim banyak command terpisah untuk satu langkah. Pisahkan tahap berisiko (preflight/test/staging/production), jangan dibuat mega-command.
- **Safety/output:** tiap blok mencetak MODE tepat (`READ ONLY`, `STAGING MUTATION`, atau `PRODUCTION MUTATION`), memeriksa host/path/proses/DB/izin secara fail-fast, menyentuh exact target saja, dan berakhir dengan `FINAL REPORT` PASS/FAIL/BLOCKED/NOT RUN sesuai bukti aktual. `READ ONLY` tidak boleh diam-diam menulis, fetch/pull, install, migrate, restart, atau cleanup.
- **Governance:** perubahan aturan ini adalah sinkronisasi dokumentasi berdasarkan keputusan OWNER, **bukan** Task ID implementasi baru, izin deploy, atau klaim test/runtime PASS.

- WEB saat keputusan ini **belum** deployed production; source/pendaftaran PM2 WEB lama telah dihapus dari folder production berdasarkan laporan OWNER. Jika hendak dipasang ulang gunakan **STAGING** di `/opt/` terlebih dahulu, dengan izin dan verifikasi live terpisah.
- `viralinmas_prod` masih merupakan DB production historis yang dipakai PAYMENT serta kontrak WEB. Walau source WEB production lama dihapus, jangan menghapus/mereset database tersebut. Jangan menganggap DB tiap aplikasi sudah terpisah.
