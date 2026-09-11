# VIRALINMAS Owner Operating Manual

**Version:** 2026-09-11 Rev. 2  
**Owner:** Solo developer / owner-operated environment  
**Recommended repo location:** `viralinmas-web/docs/owner/VIRALINMAS_OWNER_OPERATING_MANUAL.md`

> This document is a governance and operating guide. Do **not** put passwords, tokens, `.env` contents, database credentials, Telegram tokens, private links, backup codes, or recovery keys in this file or in Git.

### Owner account map

| Role | Account / identity | Purpose | Rule |
|---|---|---|---|
| Operational email / Google identity | `faiqulhikam7` | ChatGPT Plus, VPS/hosting administration, development services | Daily operational account; do not use as the only backup location |
| GitHub owner username | `faiqulhikam07` | Canonical private source repositories | Source-of-truth owner for VIRALINMAS code |
| GitHub secondary | `viralinmas` | Collaborator / backup development access | Not a second canonical mirror |
| Backup Google identity | `faiqulhikam27` | Google Drive backup / recovery storage | Keep separate from daily work; do not connect permanently to ChatGPT |

The backup Google identity exists to reduce blast radius if the operational account is compromised. It should have its own 2FA/passkey and offline recovery material. Do not make either Google account the only recovery path for the other.

## 1. Executive summary

The VIRALINMAS workspace should use one consistent project name across GitHub, local folders, VPS paths, and process names. The active naming standard is:

| Project | GitHub canonical | Local canonical | VPS target | Process target |
|---|---|---|---|---|
| Web / control plane | `faiqulhikam07/viralinmas-web` | `C:\dev-vir\viralinmas-web` | `/root/viralinmas/viralinmas-web` | `viralinmas-web`, `viralinmas-api` |
| Payment Bot | `faiqulhikam07/payment-bot` | `C:\dev-vir\payment-bot` | `/root/viralinmas/payment-bot` | `payment-bot` |
| Media Bot | `faiqulhikam07/media-bot` | `C:\dev-vir\media-bot` | `/root/viralinmas/media-bot` | `media-bot` |

GitHub ownership model:

- `faiqulhikam07` = canonical owner and source of truth.
- `viralinmas` = collaborator / backup development account, not a second canonical copy.
- Avoid maintaining duplicate active repositories under both accounts.

Current known state:

- Web canonical remote has moved to `faiqulhikam07/viralinmas-web`. The old Faiq Web history is preserved on `archive/pre-normalization-2026-09-11`. The active WIP branch was migrated separately from `main`.
- Payment canonical repo has been renamed to `faiqulhikam07/payment-bot`; local canonical is `C:\dev-vir\payment-bot`.
- Media canonical repo has been renamed to `faiqulhikam07/media-bot`; local canonical is `C:\dev-vir\media-bot`.
- Payment production still uses the old VPS directory name `/root/viralinmas/payment-next`; rename this only in a controlled maintenance window after backup and PM2 verification.

## 2. Cleanup policy: what to keep, archive, and delete

### 2.1 Active workspace rule

The top level of `C:\dev-vir` should contain only active projects and owner documentation:

```text
C:\dev-vir\
├── viralinmas-web\
├── payment-bot\
├── media-bot\
├── _archive\            # temporary only
├── _backup\             # temporary recovery only
├── .vscode\
└── VIRALINMAS.code-workspace
```

Do not keep active folders named `payment-next`, `refactor-bot`, or `bot-payment`.

### 2.2 Legacy local archives

Legacy copies moved into `_archive` should **not** remain forever. Use this gate before deleting them:

- Canonical GitHub repo is reachable and correct.
- Active local repo is clean and points to the canonical remote.
- Production has been stable after the naming migration.
- A full Git history backup (`git bundle`) exists outside the laptop.
- Any unique SQLite rehearsal DB, recovery artifact, or owner-modified file has either been intentionally discarded or copied into an encrypted backup.
- At least two independent backup locations exist.

Recommended retention: keep normalization archives for 7-30 days after the final VPS naming migration, then delete from the laptop.

### 2.3 Legacy GitHub repositories

Do not immediately delete legacy repositories just because naming is clean. First:

1. Create a `git bundle --all` backup.
2. Save the bundle in encrypted cloud storage and an offline copy.
3. Confirm canonical repos contain the required active branches and tags.
4. Keep a 30-day cooling period.
5. Then either delete the legacy repo or leave it archived/read-only if historical reference is valuable.

For the cleanest long-term owner account, deletion after the cooling period is acceptable **only after backups are verified**.

## 3. Backup architecture: practical 3-2-1 for VIRALINMAS

Use the 3-2-1 principle, but do not duplicate everything everywhere:

- **3 recoverable copies** of business-critical assets.
- **2 different storage/account boundaries**.
- **1 independent/offline copy** for disaster recovery.

### Copy A - Active systems / daily source of truth

- GitHub private canonical repositories are the **daily source of truth for source code and Git history**.
- Local working copies under `C:\dev-vir` are development workspaces, not long-term backup storage.
- VPS PostgreSQL and runtime data are production systems, not backups.

### Copy B - Backup Google Drive (`faiqulhikam27`)

The backup Google identity is intentionally separate from the operational identity. Its Drive is for **recovery assets**, not for normal development.

Store:

- owner manuals, PDF/DOCX recovery guides, and non-secret project maps;
- encrypted database dumps;
- encrypted VPS configuration/secrets backup;
- encrypted account/recovery exports;
- **periodic encrypted Git bundles for critical/private/commercial repositories**, not a daily mirror of every working tree;
- unique legacy archives that are being retired from the laptop.

Suggested structure:

```text
VIRALINMAS_BACKUP/
├── 00_RECOVERY_GUIDE/
├── 01_GIT_BUNDLES_CRITICAL/
├── 02_VPS_CONFIG_ENCRYPTED/
├── 03_DATABASE_ENCRYPTED/
├── 04_OWNER_DOCS/
├── 05_SECRETS_ENCRYPTED/
├── 06_ACCOUNT_RECOVERY_ENCRYPTED/
└── 99_LEGACY_ARCHIVE_ENCRYPTED/
```

Do **not** connect this Drive account permanently to ChatGPT. If a file must be reviewed, share/upload only the specific non-secret file needed, or connect temporarily and disconnect afterward.

### Copy C - Offline recovery copy

Use one USB drive or external SSD that is normally disconnected. Keep an encrypted copy of the most important recovery package:

- latest critical Git bundles;
- latest verified PostgreSQL dump;
- encrypted VPS configuration backup;
- owner/recovery manual;
- offline recovery material that is appropriate to keep there.

Update monthly and after major infrastructure or ownership changes.

### Recommended retention

| Backup type | Retention |
|---|---|
| PostgreSQL daily dumps | Last 7 days |
| PostgreSQL weekly | Last 4 weeks |
| PostgreSQL monthly | Last 6 months |
| Critical Git bundle | Monthly + before major migration/release + before deleting a repo |
| VPS config backup | Before every risky deploy/migration + monthly |
| Owner docs | Current + important historical versions |
| Legacy source archive | Until canonical repo + encrypted bundle + offline copy are verified |

## 4. Source-code backup and commercial-source policy

### 4.1 Normal source code: GitHub first

For ordinary day-to-day source code, **do not copy every project folder to Google Drive**. GitHub already preserves repository history, branches, tags, and remote copies better than loose ZIP folders.

Daily model:

```text
LOCAL WORKSPACE -> commit/push -> PRIVATE GITHUB CANONICAL
```

For active VIRALINMAS repos:

- `faiqulhikam07/viralinmas-web`
- `faiqulhikam07/payment-bot`
- `faiqulhikam07/media-bot`

Google Drive should not become a second live Git workspace.

### 4.2 Why one extra source backup is still required

GitHub alone is not enough for business-critical source because an owner account can be locked, compromised, repositories can be deleted, or access can be lost. The lightweight solution is **periodic Git bundles**, not constant Drive mirroring.

Create bundles:

- once per month for critical repos;
- before deleting/renaming/merging an important repo;
- before a major production migration;
- after an important stable commercial release;
- before handing a source package to a customer.

Example:

```powershell
mkdir C:\VIRALINMAS-BACKUP -Force

git -C C:\dev-vir\viralinmas-web bundle create C:\VIRALINMAS-BACKUP\viralinmas-web-YYYY-MM-DD.bundle --all
git -C C:\dev-vir\payment-bot bundle create C:\VIRALINMAS-BACKUP\payment-bot-YYYY-MM-DD.bundle --all
git -C C:\dev-vir\media-bot bundle create C:\VIRALINMAS-BACKUP\media-bot-YYYY-MM-DD.bundle --all
```

Verify before encrypting/uploading:

```powershell
git bundle verify C:\VIRALINMAS-BACKUP\payment-bot-YYYY-MM-DD.bundle
```

Then encrypt the recovery package and upload it to the backup Drive. This gives full Git history without keeping duplicate working directories in Drive.

### 4.3 Future bot/source products for sale or rental

Treat reusable commercial source as company intellectual property. Each independent product should have one private canonical repository under `faiqulhikam07` using the same naming convention as the local folder, for example:

```text
sales-bot
rental-bot
support-bot
booking-web
pos-app
```

Rules:

1. Keep the **base product/template** in a private canonical repo.
2. Keep customer secrets, tokens, channel IDs, payment credentials, and `.env` values outside Git.
3. Use Git tags/releases for versions that are sold, rented, or deployed, e.g. `v1.0.0`, `v1.1.0`.
4. Prefer configuration/feature flags over creating uncontrolled copies of the same source for every customer.
5. If a customer truly needs custom code, use a separate private repo or controlled branch with a clear customer/project code; do not mix it into the owner production bot casually.
6. Before deleting a retired commercial repo, create and verify an encrypted Git bundle and keep it in backup Drive + offline storage.
7. If a contract transfers exclusive source ownership, follow the contract and retention obligations rather than automatically keeping a private copy.

### 4.4 Sensitive data is not source code

Never rely on GitHub for:

- `.env` files;
- API/payment tokens;
- Telegram bot tokens;
- production database dumps;
- SSH private keys;
- backup/recovery codes;
- account inventory containing credentials.

These belong in encrypted backup storage, not Git.

### 4.5 Encryption before Drive upload

For one-off backups, 7-Zip AES-256 is acceptable if **Encrypt file names** is enabled and the passphrase is not stored in the same Drive account. Do not put the passphrase in a script or terminal command that will remain in history.

For a long-lived encrypted Drive vault, a client-side encryption tool such as Cryptomator can be used so files are encrypted before they reach Google Drive.

The encryption password/recovery key must have an independent recovery path: personal password manager on a trusted device and/or an offline written recovery copy stored securely.

## 5. VPS backup policy

Do not treat the VPS itself as the backup. A VPS can fail, be deleted, or be compromised.

Back up these categories separately:

### Source and deployment metadata

- Git remote and current commit SHA.
- PM2 process list/configuration.
- Reverse proxy configuration.
- service/systemd configuration if used.
- app deployment scripts.

### Database

Use PostgreSQL logical dumps (`pg_dump`) for portable backups. Keep the dump separate from code. Validate restore procedures on a disposable database periodically.

### Secrets

Secrets should never be committed to Git. Backup `.env` and other credentials only into an encrypted archive.

### Production backup gate before risky work

Before rename/migration/deploy:

1. Record current commit SHA.
2. Record PM2 process status and path.
3. Create database backup.
4. Back up the relevant config files.
5. Verify backup files exist and are non-empty.
6. Only then modify production.

## 6. Google Drive security model

### Backup account role

Use the Google identity `faiqulhikam27` as the dedicated backup/recovery Drive. The operational identity `faiqulhikam7` remains for normal ChatGPT/VPS/development activity.

Default connection policy:

```text
ChatGPT <-> backup Drive faiqulhikam27
PERMANENT CONNECTION: NO
```

Do not install broad third-party integrations against the backup Drive unless there is a clear recovery need. The purpose of this account is isolation.

Use Drive for:

- PDFs and DOCX owner documentation;
- PRD/checklists/project maps;
- encrypted `.7z` archives or encrypted vaults containing sensitive backups;
- periodic encrypted Git bundles for critical source repositories;
- encrypted database/VPS backups.

Do **not** store these as plain Google Docs/Sheets/loose text:

- passwords;
- API tokens;
- Telegram bot tokens;
- SSH private keys;
- database passwords;
- backup codes;
- recovery keys;
- full account inventories with credentials.

For encrypted archives, use a long passphrase that is not stored inside the same Drive account. Keep an offline recovery copy. Avoid logging into `faiqulhikam27` on borrowed laptops or internet-cafe computers.

## 7. Account compromise resilience

A backup is not enough if recovery depends on the same account that was compromised. Separate daily operations, backup storage, and offline recovery.

### Account/service responsibility map

| Service | Primary identity | Secondary / recovery | Purpose |
|---|---|---|---|
| ChatGPT Plus | `faiqulhikam7` | recovery handled outside ChatGPT | Technical lead, Work, documentation |
| GitHub owner | `faiqulhikam07` | `viralinmas` collaborator + offline Git bundles | Canonical private source repositories |
| VPS/hosting | `faiqulhikam7` operational identity | provider recovery + encrypted config backup | Production infrastructure |
| Google Drive backup | `faiqulhikam27` | offline encrypted copy | Disaster-recovery storage |

### GitHub

- Primary owner: `faiqulhikam07`.
- Secondary/collaborator: `viralinmas`.
- Keep 2FA/passkey and recovery material outside GitHub.
- Keep periodic offline/encrypted Git bundles for business-critical repos.
- Do not rely on one browser session or one PC.

### Operational Google identity (`faiqulhikam7`)

- Use for daily services such as ChatGPT/VPS administration.
- Enable strong 2FA/passkey.
- Do not make it the only place that stores recovery information for itself or for the backup account.

### Backup Google identity (`faiqulhikam27`)

- Use primarily for Drive backup/recovery storage.
- Enable its own 2FA/passkey and keep recovery codes offline.
- Do not keep it permanently logged in on shared/untrusted devices.
- Do not make it a routine ChatGPT connector.
- Do not store the password or recovery secret inside its own Drive.

### VPS

- Use SSH keys when the personal laptop is ready.
- Disable password-only root SSH only after key access and provider-console recovery are tested.
- Keep provider recovery steps documented.
- Keep database/config backups off the VPS.

### Telegram

- Keep owner/admin account recovery paths separate from bot tokens.
- Never commit bot tokens.
- Document bot usernames, ownership role, channel purpose, and environment, but not secret values in Git.

## 8. Shared laptop / warnet security

Treat a borrowed/shared laptop and internet cafe PC as **untrusted**. The goal is to minimize what the device ever sees.

### Do not open on a warnet PC

- password vault containing all accounts
- production `.env`
- SSH private key
- database dumps with real user data
- backup-code master file
- encrypted backup plus its password at the same time

If using a public PC is unavoidable, restrict work to source code that is already in private GitHub, documentation, and non-secret tasks. Avoid production administration.

### Before leaving the current shared laptop

Perform a credential cleanup after all important data is backed up:

1. Sign out of GitHub in VS Code and GitHub CLI.
2. Remove GitHub credentials from Windows Credential Manager.
3. Sign out of ChatGPT and browser sessions.
4. Remove browser profiles used for VIRALINMAS or sign out and clear site data.
5. Remove saved passwords/autofill from the local browser profile.
6. Remove any copied `.env`, tokens, database dumps, backup codes, SSH keys, and temporary exports.
7. Remove VS Code workspace backups containing secrets.
8. Clear terminal history if it contains sensitive commands or values.
9. Empty Recycle Bin.
10. Revoke old sessions from GitHub/Google/ChatGPT when you move to your own laptop.

Important: on SSDs and shared computers, normal file deletion is not a guaranteed forensic wipe. The safest rule is to **never store highly sensitive secrets on an untrusted machine in the first place**, and rotate/revoke secrets that were exposed there.

## 9. New personal laptop baseline

When the personal laptop is ready:

### Required software

| Tool | Purpose | Cost target |
|---|---|---|
| VS Code | Main editor | Free |
| Git | Version control | Free |
| GitHub CLI (`gh`) | GitHub auth/audit/PR workflow | Free |
| Python | Payment/Media bot development | Free |
| Node.js LTS | Web/frontend tooling | Free |
| PostgreSQL client | DB/admin/testing | Free |
| Docker Desktop or alternative | Disposable local services/testing | Free where eligible |
| 7-Zip | One-off encrypted archives (AES-256) | Free |
| Cryptomator (optional) | Client-side encrypted Google Drive vault | Free/open-source desktop |
| Password manager / encrypted vault | Secrets and recovery | Free tier/local option |
| Chrome/Firefox | Browser | Free |

### Recommended VS Code extensions

- Python
- Pylance
- Ruff
- EditorConfig
- ESLint
- Prettier
- GitHub Pull Requests and Issues
- GitLens (optional/free tier)
- Docker (if using Docker locally)

Only install AI coding extensions when they are actually being used. Avoid installing several agents that can edit the same files simultaneously. With ChatGPT Plus as the only paid AI subscription, prefer the ChatGPT/Codex workflow available to the account and free editor extensions; do not make a paid Copilot/Cursor subscription a project dependency.

## 10. AI stack with only ChatGPT Plus paid

Use paid usage where it provides the most leverage, and use free tools for execution. The default plan is **one paid AI subscription: ChatGPT Plus**. Other AI tools are optional/free and must not become required infrastructure.

### Application responsibility map

| App / tool | Main task | Account |
|---|---|---|
| ChatGPT Chat (web) | Technical lead, architecture, review, debugging decisions, scope and batch selection | `faiqulhikam7` |
| Builder.io | Frontend/UI layout, visual scaffolding, component scaffolding, design iteration | local PC / project executor |
| FREE Copilot / VS Code extension | CRUD, API wiring, TypeScript fixes, lint, small refactor, small tests | local PC |
| ChatGPT Work | Heavy multi-file work, payment consistency, DB migration, concurrency, idempotency, security-critical flows, large backend/frontend changes | `faiqulhikam7` |
| VS Code | Main editor and local terminal | local PC + GitHub `faiqulhikam07` |
| GitHub / `gh` | Canonical source, branches, tags, PRs | `faiqulhikam07` active; `viralinmas` secondary |
| Windows PowerShell | SSH/VPS administration only | VPS operational access |
| Google Drive | Backup/recovery storage only | `faiqulhikam27` |
| 7-Zip / Cryptomator | Client-side encryption before Drive | local trusted device |

### Official executor workflow

Gunakan executor paling murah yang cukup untuk task tersebut.

#### Frontend / UI

1. Builder.io
2. FREE Copilot / VS Code extension
3. MANUAL GPT Chat
4. GPT Work hanya jika frontend task benar-benar menjadi kompleks

#### Backend ringan

1. FREE Copilot
2. MANUAL GPT Chat
3. GPT Work

#### Backend berat / payment / database migration / concurrency / idempotency / security

- GPT Work hanya bila justified by complexity dan quota.
- Untuk task berat, ChatGPT Chat tetap menjadi source of truth, reviewer, dan penjaga production safety.

#### Builder.io guardrails

Builder.io harus digunakan untuk frontend/UI oleh default, tetapi tidak boleh mengubah file di bawah ini kecuali ada scope eksplisit:

- backend/
- migrations/
- payment-bot/
- .env
- secrets
- production config

#### Owner responsibilities

Owner tetap bertanggung jawab atas:

- `git add`
- commit
- push
- merge
- deploy
- production actions


### ChatGPT Chat - Technical lead / brain

Use for:

- architecture decisions
- PRD/checklist review
- risk analysis
- debugging interpretation
- batch scoping
- review of Work/Copilot results
- production gate decisions
- final SUDAH / PROSES / BELUM status

### ChatGPT Work - Heavy local executor

Use when a task is large enough to justify usage:

- multi-file audits
- workspace normalization
- broad test batches
- documentation consolidation
- repository comparison
- large but bounded refactors

Work must stop before destructive production operations unless explicitly authorized.

### VS Code - Source of local truth

Use for:

- editing files
- running tests
- Git operations
- reviewing diffs
- local commits/pushes

### GitHub - Remote source of truth

Canonical owner: `faiqulhikam07`.

Canonical repos:

- `faiqulhikam07/viralinmas-web`
- `faiqulhikam07/payment-bot`
- `faiqulhikam07/media-bot`

### Free/limited AI helpers

Use them only as optional executors for small tasks. Do not let multiple agents edit the same files concurrently. ChatGPT remains the decision/review layer.

Dalam praktik owner-facing, urutan executor yang disarankan adalah:

- Builder.io untuk frontend/UI layout dan scaffolding;
- FREE Copilot untuk CRUD, API wiring, TypeScript fixes, lint, small refactor, dan small tests;
- MANUAL GPT Chat untuk review/arah saat scope kecil tetapi perlu pair-programming;
- GPT Work untuk task berat yang memang membutuhkan multi-file audit / payment consistency / migration / concurrency / idempotency / security-critical flow.

## 11. Terminal responsibility model

Keep this convention permanent:

### VS Code Terminal

For local development:

- `git status`, `git diff`, `git fetch`, `git push`
- tests
- builds
- local file operations
- GitHub CLI

### Windows PowerShell outside VS Code

Use only for VPS/remote administration:

- `ssh`
- `scp`
- emergency VPS commands

This separation reduces accidental production operations.

## 12. Owner prompting style - default rules

Every coding/operations session should use these rules:

- Language: Indonesian.
- Assume solo junior developer.
- Give exact folder and terminal name before commands.
- Prefer coherent batches, normally 2-5 files or one feature slice.
- Do not rewrite unrelated code.
- Use checkpoints after every batch.
- Show exact expected result.
- Separate `CODED`, `AUTOMATED TESTED`, `LOCAL PASS`, `STAGING PASS`, and `PRODUCTION VERIFIED`.
- Never claim a test was run without actual output.
- Use path-specific `git add`; never `git add .` for owner workflow.
- Never force push, hard reset, delete backups, change production, or expose secrets without explicit scope.
- One executor at a time on the same files.
- Owner retains final commit/push unless explicitly delegated.
- End important checkpoints with `SUDAH / PROSES / BELUM`.

### Standard prompt for GPT Chat

```text
Lanjut VIRALINMAS.

Peran kamu: Technical Lead / reviewer / source of truth.
Bahasa: Indonesia.
Saya solo junior developer.

Kerja dalam batch yang cukup besar tapi aman.
Sebutkan terminal dan folder yang digunakan.
Jangan rewrite file yang tidak terkait.
Jangan menganggap test PASS kalau belum ada output.
Jangan sentuh production/secrets tanpa scope eksplisit.
Gunakan path-specific git add, bukan git add .

Setelah setiap batch berikan:
- yang berubah
- test/gate
- hasil faktual
- next action
- SUDAH / PROSES / BELUM
```

### Standard prompt for ChatGPT Work

```text
KERJAKAN LANGSUNG batch berat ini secara lokal.

Preserve seluruh perubahan owner.
Audit dulu sebelum edit.
Jangan SSH/deploy/ubah production.
Jangan membuka atau mencetak secrets.
Jangan reset --hard, git clean -fd, force push, atau git add .
Jalankan test yang relevan dan laporkan output faktual.
STOP sebelum commit/push kecuali saya memberi izin eksplisit.

Output akhir:
1. Executive summary
2. file berubah
3. tests + hasil
4. git status
5. risiko/temuan
6. SUDAH / PROSES / BELUM
```

### Fresh PC / warnet prompt

```text
Saya pindah komputer.
Jangan anggap tool/login sudah tersedia.
Mulai dari audit read-only:
- lokasi workspace
- git status
- branch/HEAD/origin
- tool versions
- auth account aktif
- file project docs/CURRENT_TASK

Jangan ubah source sebelum baseline jelas.
Jangan minta atau mencetak token/password.
```

## 13. Repository documentation structure

Put owner-operating documentation in one canonical repo, recommended under `viralinmas-web` because it is the management/control-plane repository.

Recommended structure:

```text
viralinmas-web/docs/owner/
├── VIRALINMAS_OWNER_OPERATING_MANUAL.md
├── BACKUP_AND_RECOVERY.md
├── SOURCE_CODE_AND_RELEASE_POLICY.md
├── ACCOUNT_AND_ACCESS_MAP.md
├── DEVICE_SECURITY_CHECKLIST.md
└── AI_WORKFLOW.md
```

Rules:

- These documents contain structure, roles, procedures, account names, and non-secret IDs only.
- Secrets are stored outside Git in an encrypted vault.
- PDFs/DOCX exports are stored in Google Drive for offline reading.

## 14. Project map for the owner notebook

### VIRALINMAS WEB

- Local: `C:\dev-vir\viralinmas-web`
- GitHub: `faiqulhikam07/viralinmas-web`
- Purpose: web/control plane, FastAPI + frontend, bot management.
- Main branch: stable integration baseline.
- WIP branch: current feature work.

### PAYMENT BOT

- Local: `C:\dev-vir\payment-bot`
- GitHub: `faiqulhikam07/payment-bot`
- VPS current: `/root/viralinmas/payment-next`
- VPS target: `/root/viralinmas/payment-bot`
- PM2: `payment-bot`
- Production code must not be renamed until a maintenance gate is prepared.

### MEDIA BOT

- Local: `C:\dev-vir\media-bot`
- GitHub: `faiqulhikam07/media-bot`
- VPS target: `/root/viralinmas/media-bot`
- Production deployment status should be documented when deployed.

### FUTURE COMMERCIAL PRODUCTS

Use the same name at every layer whenever possible:

```text
GitHub                  Local                         VPS (if deployed)
faiqulhikam07/rental-bot C:\dev-vir\rental-bot     /root/viralinmas/rental-bot
faiqulhikam07/sales-bot  C:\dev-vir\sales-bot      /root/viralinmas/sales-bot
```

Do not create multiple ambiguous names such as `*-next`, `refactor-*`, `new-*`, or `final-*` for active projects. Temporary migrations belong in branches or `_archive`, not active project names.

## 15. Next cleanup and migration sequence

1. Keep the three active local repos clean.
2. Keep GitHub as the daily source backup; create verified Git bundles only for critical recovery checkpoints (monthly / major migration / stable commercial release).
3. Encrypt critical Git bundles, database/config backups, and secret exports before uploading them to the `faiqulhikam27` Drive.
4. Copy the owner manual and non-secret backup guide to the backup Drive normally.
5. Create/verify the encrypted backup folder structure.
6. Back up production database/config before VPS rename.
7. Rename Payment VPS directory from `payment-next` to `payment-bot` in a controlled window.
8. Update PM2 path/cwd and Git remote, verify `.env` symlink, package query, startup, smoke test, then `pm2 save`.
9. After stable operation and two independent backups, delete obsolete local archives.
10. After a cooling period and verified bundles, remove or archive obsolete GitHub repositories under `viralinmas`.
11. Before returning the shared laptop, perform the device cleanup checklist and revoke old sessions.

## 16. Monthly owner checklist

- [ ] GitHub canonical repos reachable.
- [ ] Local active repos clean or intentional WIP documented.
- [ ] Critical-repo Git bundle checkpoint created/verified if due (monthly or before a major migration/release).
- [ ] PostgreSQL backup exists and latest restore test date is known.
- [ ] Encrypted backup Drive (`faiqulhikam27`) updated; no plaintext secrets present.
- [ ] Offline USB/external backup updated.
- [ ] No plain secrets in Drive/Git/Docs.
- [ ] VPS updates/security status reviewed.
- [ ] Recovery codes/passkey recovery for both operational and backup accounts stored offline.
- [ ] Legacy archives older than retention window reviewed/deleted.
- [ ] Project map and CURRENT_TASK updated.

## 17. Emergency recovery order

If the main laptop/account is lost:

1. Recover the operational identity (`faiqulhikam7`) and GitHub owner (`faiqulhikam07`) using independent offline recovery material; use `faiqulhikam27` only as backup storage, not as the sole recovery dependency.
2. Use GitHub canonical repos or encrypted Git bundles to restore source.
3. Recover VPS access using the provider console/recovery path.
4. Restore configuration and database from the latest verified encrypted backup.
5. Rotate credentials that might have been exposed.
6. Re-register the new development device and remove old sessions.
7. Validate bots/web from read-only checks before enabling writes.

