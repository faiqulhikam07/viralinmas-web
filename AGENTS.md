# WEB — Agent Rules

Repo: `faiqulhikam07/viralinmas-web`

## 1. Task & sync

- OWNER menentukan arah, prioritas, keputusan produk, dan boleh memberi task singkat atau cukup berkata **“lanjut WEB”**.
- `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` + Master PRD adalah product/domain map existing; `docs/CURRENT_TASK.md` adalah execution ledger.
- GPT Chat/orchestrator boleh membentuk atau memilih task berikutnya dari **existing canonical PLAN scope** yang dependency/decision gate-nya cukup jelas ketika OWNER meminta lanjut WEB. Codex Cloud/Codex Cloud/Work/Kilo/executor tidak boleh menciptakan scope baru sendiri.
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

- **GPT Chat:** orchestrator; may edit Notion + GitHub and execute work. It refines raw task input into clear title/scope/guardrails/acceptance, then syncs the same detail to Notion + GitHub before execution/handoff.
- **Codex Cloud:** cloud coding + automated test workspace. GitHub tetap source of truth; jalankan backend tests/Alembic checks/frontend lint-build langsung di Codex Cloud bila environment mendukung. GitHub Actions bukan runner default dan ini tidak memberi izin VPS/production.
- **Work Cloud:** executes from GitHub/cloud.
- **Kilo local:** local + GitHub only; never claims Notion sync. OWNER returns Kilo result to GPT Chat for Notion sync.

### Test routing — device-aware

- **OWNER berkata Kilo** = OWNER sedang punya PC/warnet. Kilo/local clone adalah runner utama: implement → seluruh required automated tests lokal → docs/task sync → commit → merge/push `main` setelah PASS. Jangan memakai VPS staging hanya untuk automated tests yang bisa jalan lokal.
- **OWNER berkata Codex / Codex Cloud** = gunakan Codex Cloud sebagai workspace coding + automated verification utama saat OWNER HP-only: implement → backend tests/Alembic/frontend lint-build sesuai test contract → PASS → docs/task sync → commit → merge/push `main`. GitHub Actions tidak diperlukan. Jika acceptance benar-benar runtime/VPS-specific, simpan candidate branch + exact SHA dan handoff bagian itu ke VPS Lead.
- **OWNER berkata Work** = Work mengimplementasikan dari GitHub/cloud, tetapi jangan bergantung pada GitHub Actions sebagai default runner. Jika Work tidak bisa menjalankan required tests sendiri, push **task branch + exact candidate SHA** dan **jangan merge ke `main` dulu**.
- Repo Chat menentukan **apa yang wajib dites** dan verdict acceptance.
- Untuk candidate Codex/Work yang belum terverifikasi, Repo Chat membuat handoff ke **VPS Lead/VPS Chat** berisi repo, task, exact branch/SHA, dan daftar test wajib.
- VPS Lead menyiapkan runner **isolated STAGING/test** ke exact SHA tersebut dan FINAL REPORT; OWNER yang menjalankan command VPS.
- Setelah required verification PASS untuk exact candidate, baru merge/push `main` dan selesaikan task.
- VPS tetap dipakai langsung bila acceptance memang VPS/runtime/live-service-only. GitHub Actions yang kebetulan berhasil boleh menjadi evidence, tetapi bukan dependency wajib workflow.

## 2. Repository lock

Work only in WEB unless OWNER explicitly authorizes cross-repo scope. Do not inspect/mutate PAYMENT, MEDIA, MENFESS, AUTOPOST, production, or sibling repos merely for context.
Every handoff prompt must name `REPO: WEB`, `GITHUB: faiqulhikam07/viralinmas-web`, local root when relevant, and out-of-scope repos/production.
- Every prompt/handoff to Codex Cloud, Work, Kilo, or another executor must be sent as **one fenced `text` block**: plain-text, scrollable, and copy-paste-safe. Keep explanation outside the block; never mix chat prose into the executor prompt.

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
GPT Chat prepares one copy-paste-safe VPS command block from current VPS rules/state; OWNER runs it and returns output. Codex Cloud/Work/Kilo return repository/test evidence only.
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
