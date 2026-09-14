# VIRALINMAS Daily Workflow

**Status:** Canonical solo-development flow
**Updated:** 2026-09-15

## 1. Fresh PC / warnet

```text
install minimum tools
-> clone hanya repo yang sedang dikerjakan
-> gunakan account/scope minimum
-> jangan copy production env/database/SSH root credential
-> baca AGENTS + docs/CURRENT_TASK
-> verify repo/branch/status
```

Minimum tools bergantung pada repo:

- Semua repo: Git, VS Code, dan browser.
- Bot: Python 3.12.
- Web frontend: Node.js/npm.
- Web backend: Python 3.12 + PostgreSQL development.
- Docker hanya bila exact task memerlukannya.

Jangan memasang atau menyimpan 9Router provider credential pada warnet bila
gateway VPS dapat diakses melalui private path.

## 2. Pilih satu project

| Work | Repository |
|---|---|
| Web/API/frontend/shared schema/deploy | `C:\dev-vir\viralinmas-web` |
| Payment Telegram runtime | `C:\dev-vir\payment-bot` |
| Media Bot | `C:\dev-vir\media-bot` |
| Menfess Bot | `C:\dev-vir\menfess` |
| Explicit cross-repo audit | `C:\dev-vir` |

Default: buka satu repo, bukan seluruh workspace.

## 3. Read context

Urutan minimum:

1. `AGENTS.md`.
2. `docs/CURRENT_TASK.md`.
3. README untuk entry point/setup.
4. ARCHITECTURE/DECISIONS yang relevan.
5. Source dan test target.
6. Master PRD/checklist hanya bila task memengaruhi portfolio/product contract.

Jika docs dan Git/source berbeda, jangan menebak. Catat conflict dan gunakan
source/test/Git sebagai fakta implementasi; owner decision tetap authority.

## 4. Pre-task Git check

Read-only:

```powershell
git status --short
git branch --show-current
git log -1 --oneline
git remote -v
```

Jangan pull/rebase otomatis ketika working tree memiliki perubahan lokal.

## 5. Plan and implement

- GPT Chat menetapkan goal, scope, acceptance criteria, risk, dan executor.
- Satu executor menulis satu file/domain pada satu waktu.
- Default batch adalah satu coherent feature slice.
- Jangan broaden scope, membuka secret, atau menyentuh production tanpa exact
  authorization.
- Shared PostgreSQL schema berubah melalui Web/Alembic.

## 6. Test

Mulai dari test terfokus, lalu regression sesuai risiko.

| Repo | Baseline command family |
|---|---|
| Web backend | `pytest`, `alembic check` |
| Web frontend | lint, type/build checks |
| Payment | `unittest`, storage preflight |
| Media | `unittest discover` |
| Menfess | `compileall`, `pytest` |

Jangan menjalankan Telegram live, production DB, atau migration production
sebagai test biasa.

## 7. Review gate

Sebelum checkpoint:

```powershell
git diff --check
git status --short
git diff --stat
git diff
```

Review:

- scope dan changed files;
- test evidence;
- API/schema/data impact;
- secret/runtime-data exposure;
- ambiguous delivery, idempotency, dan rollback bila relevan;
- docs yang benar-benar terdampak.

Critical/high-risk checkpoint memerlukan senior final review sebelum production.

## 8. Owner Git checkpoint

Owner melakukan staging, commit, push, merge, dan tag. Gunakan path-spesifik;
jangan `git add .`.

```powershell
git add path\file1 path\file2
git diff --cached --check
git diff --cached --stat
git status --short
```

AI/agent berhenti sebelum Git mutation kecuali owner mengubah policy secara
eksplisit untuk exact task.

## 9. Deploy

- Hanya setelah owner approval, clean reviewed commit, backup, dan preflight.
- Verifikasi exact VPS path/environment tanpa mencetak secret.
- Runbook harus berasal dari repo/current infrastructure docs.
- Old Domainesia instructions tidak boleh digunakan.
- Production success hanya boleh diklaim dari live evidence.

## 10. Documentation checkpoint

- `docs/CURRENT_TASK.md`: satu-satunya active task status repo.
- Master Checklist: portfolio implementation status.
- CHANGELOG: stable/merged milestone saja.
- README: hanya berubah bila cara memahami/menjalankan project berubah.
- PRD: hanya berubah jika product contract/roadmap/architecture decision berubah.

## 11. Before leaving a public PC

1. Pastikan WIP penting sudah direview dan disimpan pada feature branch GitHub.
2. Sign out GitHub, VS Code sync, ChatGPT, dan browser profile.
3. Hapus local env, clone, tunnel configuration, dan temporary export yang
   memang dibuat pada PC tersebut.
4. Hapus stored credentials dari credential manager/browser.
5. Jangan meninggalkan SSH key, root credential, token, DB dump, backup code,
   provider credential, atau private asset map.
6. Revoke/rotate credential yang benar-benar terekspos.

## 12. 9Router client path

Current model:

```text
Windows / warnet
-> SSH tunnel or approved private path
-> SumoPod
-> 127.0.0.1:20128
-> 9Router
```

Restricted tunnel user masih PLANNED/UNVERIFIED. Jangan menjadikan root SSH
credential sebagai shortcut daily access pada public PC.
