# VIRALINMAS — Owner Security & Recovery

**Status:** Canonical owner operational guide  
**Updated:** 2026-09-13  
**Applies to:** Solo developer / owner-operated environment

> Do **not** put passwords, tokens, `.env` contents, database credentials, Telegram tokens, private links, backup codes, or recovery keys in this file or in Git.

## 1. Backup Architecture: 3-2-1 for VIRALINMAS

Use the 3-2-1 principle:

- **3 recoverable copies** of business-critical assets.
- **2 different storage/account boundaries**.
- **1 independent/offline copy** for disaster recovery.

### Copy A — Active systems / daily source of truth

- GitHub private canonical repositories are the **daily source of truth for source code and Git history**.
- Local working copies under `C:\dev-vir` are development workspaces, not long-term backup storage.
- VPS PostgreSQL and runtime data are production systems, not backups.

### Copy B — Backup Google Drive (`faiqulhikam27`)

The backup Google identity is intentionally separate from the operational identity. Its Drive is for **recovery assets**, not for normal development.

Store:

- owner manuals, PDF/DOCX recovery guides, and non-secret project maps;
- encrypted database dumps;
- encrypted VPS configuration/secrets backup;
- encrypted account/recovery exports;
- periodic encrypted Git bundles for critical/private/commercial repositories;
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

Do **not** connect this Drive account permanently to ChatGPT.

### Copy C — Offline recovery copy

Use one USB drive or external SSD that is normally disconnected. Keep an encrypted copy of:

- latest critical Git bundles;
- latest verified PostgreSQL dump;
- encrypted VPS configuration backup;
- owner/recovery manual;
- offline recovery material.

Update monthly and after major infrastructure or ownership changes.

### Backup retention

| Backup type | Retention |
|---|---|
| PostgreSQL daily dumps | Last 7 days |
| PostgreSQL weekly | Last 4 weeks |
| PostgreSQL monthly | Last 6 months |
| Critical Git bundle | Monthly + before major migration/release + before deleting a repo |
| VPS config backup | Before every risky deploy/migration + monthly |
| Owner docs | Current + important historical versions |
| Legacy source archive | Until canonical repo + encrypted bundle + offline copy are verified |

### Source-code backup and Git bundles

For ordinary day-to-day source code, **do not copy every project folder to Google Drive**. GitHub preserves repository history better than loose ZIP folders.

Daily model:

```text
LOCAL WORKSPACE -> commit/push -> PRIVATE GITHUB CANONICAL
```

Create periodic Git bundles (not daily mirroring):

- once per month for critical repos;
- before deleting/renaming/merging an important repo;
- before a major production migration;
- after an important stable commercial release.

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

Then encrypt the recovery package and upload to backup Drive.

### Commercial source products

Treat reusable commercial source as IP. Each product gets one private canonical repo under `faiqulhikam07`. Keep customer secrets outside Git. Use Git tags/releases for sold/rented versions. Before deleting, create and verify an encrypted Git bundle.

### Sensitive data is not source code

Never rely on GitHub, VS Code Settings Sync, or any cloud sync for `.env` files, API/payment tokens, Telegram bot tokens, production database dumps, SSH private keys, backup/recovery codes, or credential inventories.

### Encryption before Drive upload

7-Zip AES-256 with **Encrypt file names** enabled is acceptable for one-off backups. For long-lived vaults, use Cryptomator or similar client-side encryption. Keep the encryption password/recovery key in a personal password manager or offline written recovery copy.

## 2. VPS Backup Policy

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

Backup `.env` and other credentials only into an encrypted archive. Never commit to Git.

### Production backup gate before risky work

Before rename/migration/deploy:

1. Record current commit SHA.
2. Record PM2 process status and path.
3. Create database backup.
4. Back up the relevant config files.
5. Verify backup files exist and are non-empty.
6. Only then modify production.

## 3. Google Drive Security Model

### Backup account role

Use `faiqulhikam27` as the dedicated backup/recovery Drive. The operational identity `faiqulhikam7` remains for normal ChatGPT/VPS/development activity.

Default connection policy:

```text
ChatGPT <-> backup Drive faiqulhikam27
PERMANENT CONNECTION: NO
```

Use Drive for: PDFs/DOCX owner documentation, PRD/checklists/project maps, encrypted archives containing sensitive backups, periodic encrypted Git bundles, encrypted database/VPS backups.

Do **not** store as plain text: passwords, API tokens, Telegram bot tokens, SSH private keys, database passwords, backup codes, recovery keys, full account inventories with credentials.

## 4. Account Compromise Resilience

Separate daily operations, backup storage, and offline recovery.

### Account/service responsibility map

| Service | Primary identity | Secondary / recovery | Purpose |
|---|---|---|---|
| ChatGPT Plus | `faiqulhikam7` | recovery handled outside ChatGPT | Technical lead, Work, documentation |
| GitHub owner | `faiqulhikam07` | `viralinmas` collaborator + offline Git bundles | Canonical private source repositories |
| VPS/hosting | `faiqulhikam7` | provider recovery + encrypted config backup | Production infrastructure |
| Google Drive backup | `faiqulhikam27` | offline encrypted copy | Disaster-recovery storage |

### GitHub

- Primary owner: `faiqulhikam07`.
- Secondary/collaborator: `viralinmas`.
- Keep 2FA/passkey and recovery material outside GitHub.
- Keep periodic offline/encrypted Git bundles for business-critical repos.

### Operational Google identity (`faiqulhikam7`)

- Enable strong 2FA/passkey.
- Do not make it the only place storing recovery information for itself or the backup account.

### Backup Google identity (`faiqulhikam27`)

- Enable its own 2FA/passkey and keep recovery codes offline.
- Do not keep it permanently logged in on shared/untrusted devices.
- Do not store the password or recovery secret inside its own Drive.

### VPS

- Use SSH keys when the personal laptop is ready.
- Disable password-only root SSH only after key access and provider-console recovery are tested.
- Keep provider recovery steps documented.
- Keep database/config backups off the VPS.

### Telegram

- Keep owner/admin account recovery paths separate from bot tokens.
- Never commit bot tokens.

## 5. Shared Laptop / Warnet Security

Treat a borrowed/shared laptop and internet cafe PC as **untrusted**.

### Settings Sync is not a secrets vault

VS Code Settings Sync menyinkronkan profile, extensions, dan editor settings —
**bukan secrets**. Jangan pernah mengandalkan Settings Sync untuk mentransfer:

- `.env`
- Telegram bot tokens
- database passwords
- API keys
- SSH private keys
- production credentials
- 9Router provider OAuth/session credentials

Semua secret harus dikonfigurasi manual di setiap PC dan **tidak boleh** pernah
disimpan ke Git, chat, docs, atau Settings Sync.

### Jangan sync/copy .env ke Git

- `.env` **never** di-commit atau di-push ke Git repository.
- Jangan copy `.env` production ke warnet/PC baru.
- Gunakan `.env.example` dengan nilai kosong/fake sebagai template.
- Konfigurasi `.env` lokal secara manual di setiap PC.

### Do not open on a warnet PC

- password vault containing all accounts
- production `.env`
- SSH private key
- database dumps with real user data
- backup-code master file
- encrypted backup plus its password at the same time

If using a public PC is unavoidable, restrict work to source code already in private GitHub, documentation, and non-secret tasks.

### Before leaving the current shared laptop

Verify and complete every item before leaving:

1. Sign out of GitHub in VS Code and GitHub CLI.
2. Remove GitHub credentials from Windows Credential Manager.
3. Sign out of VS Code Settings Sync.
4. Sign out of ChatGPT and browser sessions.
5. Remove browser profiles used for VIRALINMAS or sign out and clear site data.
6. Remove saved passwords/autofill from the local browser profile.
7. Remove any copied `.env`, tokens, database dumps, backup codes, SSH keys, and temporary exports.
8. Remove any manually stored 9Router/provider credentials.
9. Remove VS Code workspace backups containing secrets.
10. Clear terminal history if it contains sensitive commands or values.
11. Empty Recycle Bin.
12. Revoke old sessions from GitHub/Google/ChatGPT when you move to your own laptop.

Shared/warnet PCs are temporary/untrusted devices. Normal file deletion is not
a guaranteed forensic wipe. **Never store highly sensitive secrets on an untrusted
machine in the first place**, and rotate/revoke secrets that were exposed there.

## 6. New Personal Laptop Baseline

When the personal laptop is ready:

### VS Code Profile & Settings Sync

- Sign in VS Code with owner's GitHub account (`faiqulhikam07`)
- Enable Settings Sync
- Activate **VIRALINMAS DEV** profile (synced automatically)
- Verify Kilo Code is enabled after sync completes
- Remember: Settings Sync account and Git commit identity are separate concepts

### Required software

| Tool | Purpose |
|---|---|
| VS Code | Main editor |
| Git | Version control |
| GitHub CLI (`gh`) | GitHub auth/audit/PR workflow |
| Python | Payment/Media bot development |
| Node.js LTS | Web/frontend tooling |
| PostgreSQL client | DB/admin/testing |
| Docker Desktop or alternative | Disposable local services/testing |
| 7-Zip | One-off encrypted archives (AES-256) |
| Cryptomator (optional) | Client-side encrypted Google Drive vault |
| Password manager / encrypted vault | Secrets and recovery |
| Chrome/Firefox | Browser |

### Recommended VS Code extensions

- Python, Pylance, Ruff, EditorConfig, ESLint, Prettier
- GitHub Pull Requests and Issues
- GitLens (optional/free tier)
- Docker (if using Docker locally)

Only install AI coding extensions when actually being used. Avoid installing several agents that can edit the same files simultaneously.

### Terminal responsibility model

**VS Code Terminal** — local development: `git status`, `git diff`, `git fetch`, `git push`, tests, builds, local file operations, GitHub CLI.

**Windows PowerShell outside VS Code** — VPS/remote only: `ssh`, `scp`, emergency VPS commands.

## 7. Monthly Owner Checklist

- [ ] GitHub canonical repos reachable.
- [ ] Local active repos clean or intentional WIP documented.
- [ ] Critical-repo Git bundle checkpoint created/verified if due (monthly or before major migration/release).
- [ ] PostgreSQL backup exists and latest restore test date is known.
- [ ] Encrypted backup Drive (`faiqulhikam27`) updated; no plaintext secrets present.
- [ ] Offline USB/external backup updated.
- [ ] No plain secrets in Drive/Git/Docs.
- [ ] VPS updates/security status reviewed.
- [ ] Recovery codes/passkey recovery for both operational and backup accounts stored offline.
- [ ] Legacy archives older than retention window reviewed/deleted.
- [ ] Project map and CURRENT_TASK updated.

## 8. Emergency Recovery Order

If the main laptop/account is lost:

1. Recover the operational identity (`faiqulhikam7`) and GitHub owner (`faiqulhikam07`) using independent offline recovery material; use `faiqulhikam27` only as backup storage, not as the sole recovery dependency.
2. Use GitHub canonical repos or encrypted Git bundles to restore source.
3. Recover VPS access using the provider console/recovery path.
4. Restore configuration and database from the latest verified encrypted backup.
5. Rotate credentials that might have been exposed.
6. Re-register the new development device and remove old sessions.
7. Validate bots/web from read-only checks before enabling writes.
