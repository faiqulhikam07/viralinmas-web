# WEB — START HERE

Repo: `faiqulhikam07/viralinmas-web`  
Local root: `C:\dev-vir\viralinmas-web`

## Clone / bootstrap lokal

Jika repo belum ada di PC/warnet:

```powershell
Set-Location C:\dev-vir
git clone https://github.com/faiqulhikam07/viralinmas-web.git viralinmas-web
Set-Location .\viralinmas-web
git switch main
git pull --ff-only origin main
git status -sb
```

Jika folder `C:\dev-vir\viralinmas-web` sudah ada, **jangan clone ulang**. Verifikasi remote/branch/worktree existing dulu dan jangan menimpa WIP.

## Siapa baca apa

- **OWNER:** pantau portfolio/fitur/task terutama lewat Notion; untuk setup PC/warnet, dependency, executor, Git mode, dan workflow lintas project gunakan `OWNER_HANDBOOK.md`.
- **GPT/Agent WEB:** baca `AGENTS.md` → file ini → `CURRENT_TASK.md` + checklist/PRD yang relevan. Buka DESIGN/ARCHITECTURE/deploy/audit hanya sesuai impact task.
- Jangan membaca seluruh archive/audit/chat-context lama sebagai startup rutin. Itu evidence historis, bukan current authority.

## Baca ini dulu

- Task execution/status → `CURRENT_TASK.md`
- Product/domain map → `prd/VIRALINMAS_MASTER_CHECKLIST.md`
- Product contract/detail → `prd/VIRALINMAS_MASTER_PRD.md`
- Owner handbook lintas VIRALINMAS / setup PC-warnet → `OWNER_HANDBOOK.md`
- Design/UI → `design/DESIGN.md`
- Architecture → `architecture/ARCHITECTURE.md`
- Dependency manifests → `../backend/requirements.txt` dan `../frontend/package.json`
- Docs lain → ikuti canonical docs yang dirujuk dari owner map dan repo source.

## Workflow task

1. OWNER memberi arah/task singkat atau cukup meminta lanjut WEB.
2. GPT Chat cek latest `main` + Master Checklist/PRD + `CURRENT_TASK.md`. Bila tidak ada task executable, orchestrator boleh memilih **existing PLAN scope** yang paling ready; ID domain baru tetap OWNER-only.
3. Task dirapikan dengan Master Checklist ID/domain, scope lock, dependency, guardrail, dan acceptance; Notion ↔ GitHub disamakan.
4. Executor mengubah `BELUM → PROSES`, mengerjakan scope, menjalankan tests, melakukan impact-based docs/dependency sync, lalu commit/merge/push `main`.
5. Source-complete implementation task → `DONE` tanpa menunggu manual validation yang bukan acceptance task. Blocker nyata → `BLOCKED`.
6. Untuk task yang tujuan utamanya staging/browser/pre-deploy QA, validation tersebut memang acceptance dan task belum DONE sebelum evidence selesai.
7. Same-scope finding membuka task lama; requirement/flow baru memakai task baru.

Task status: `BELUM / PROSES / BLOCKED / PARKIR / DONE`. Master Checklist tetap memakai status OWNER `DONE / PLAN / PARKIR`. Task ID memakai `VIR-WEB-###`; domain memakai existing ID seperti `AUTH-*`, `COM-*`, `OPS-*`.

Default Git mode = **AGENT-AUTO**. Untuk pekerjaan substantive di warnet/PC tidak stabil, gunakan task branch + push checkpoint lebih awal; merge `main` hanya setelah required automated acceptance PASS. OWNER dapat override ke **OWNER-MANUAL**. PR hanya bila OWNER meminta/GitHub memaksa.

## VPS

Default runtime target is **STAGING**. Production is touched only when OWNER explicitly says production. Use WEB's isolated staging runtime/data and only OWNER-provided staging resources; never substitute production or sibling-repo resources.

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Production tetap perlu izin eksplisit.

Jika Notion ↔ GitHub konflik: **TASK CONFLICT — OWNER DECISION REQUIRED**.
