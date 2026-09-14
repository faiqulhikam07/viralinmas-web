# VIRALINMAS Owner Security and Recovery Policy

**Status:** Canonical non-secret policy
**Updated:** 2026-09-15

This repository stores policy only. Account identities, credential locations,
private asset maps, recovery codes, provider recovery steps, encrypted archive
passwords, and production backup details belong in `VIRALINMAS_OWNER`, outside
Git.

## 1. Data boundary

- `VIRALINMAS`: non-secret workspace/GPT artifacts as needed.
- `VIRALINMAS_OWNER`: owner-private recovery, encrypted backups, account and
  asset inventory, VPS notes, and credential-location references.
- GitHub: reviewed source and non-secret documentation.
- VPS: production runtime and data, not a backup.
- Local workspace: development and WIP, not a long-term backup.

See [`../workspace/DATA_MAP.md`](../workspace/DATA_MAP.md).

## 2. 3-2-1 backup policy

Maintain:

- three recoverable copies of business-critical assets;
- two different storage/account boundaries;
- one offline or independently controlled encrypted copy.

Recommended categories:

- encrypted PostgreSQL logical dumps;
- encrypted VPS configuration/environment backup;
- periodic verified Git bundles for critical private repos;
- owner/recovery manual;
- private account and Telegram asset map;
- unique legacy archive that cannot be reproduced.

Do not upload plaintext env files, tokens, keys, database dumps, recovery codes,
or private identity maps.

## 3. Source backup

Day-to-day source continuity:

```text
local reviewed work
-> owner commit/push
-> private GitHub canonical repository
```

Use encrypted Git bundles periodically and before major rename, migration,
release, or archive cleanup. Verify a bundle before relying on it.

## 4. Database backup

- Use PostgreSQL logical dumps for production portability.
- Keep dumps outside source repositories.
- Encrypt before off-server storage.
- Maintain retention appropriate to daily/weekly/monthly recovery needs.
- Test restore on an isolated disposable database.
- A backup file that has never passed restore validation is not sufficient
  recovery evidence.

## 5. Production change gate

Before risky deploy, migration, or rename:

1. Record current commit/process/path without exposing secret values.
2. Create and verify a database backup.
3. Back up relevant restricted config.
4. Confirm rollback/recovery steps.
5. Obtain exact owner approval.
6. Run preflight.
7. Verify production from live evidence after the change.

## 6. Account and Telegram resilience

- Separate daily operations, backup storage, and recovery authority.
- Keep strong multi-factor recovery outside the account it protects.
- Bot platform ownership, application owner/admin IDs, and channel/group
  ownership are different boundaries.
- Application roles come from environment/config and should support multiple
  owner/admin IDs where the product requires failover.
- Do not replace a bot, change its username, or revoke its token solely because
  an operator account is temporarily inaccessible.
- Private handles, numeric IDs, tokens, invite links, and recovery details must
  not be written in project docs.

## 7. Shared/public PC policy

Treat a warnet or borrowed device as untrusted.

Do not bring:

- production env or database;
- SSH private/root credential;
- password vault containing all accounts;
- Telegram session/token;
- provider credential;
- backup codes or private recovery archive.

Use minimum-scope accounts. Prefer an approved restricted SSH tunnel to the
9Router VPS gateway instead of installing provider credentials locally.
Restricted tunnel access remains a separately verified infrastructure task.

Before leaving:

1. Ensure important WIP is reviewed and stored in GitHub.
2. Sign out GitHub, VS Code sync, ChatGPT, and browser profiles.
3. Remove cloned repos, local env, tunnel config, and temporary exports.
4. Remove stored credentials from browser/credential manager.
5. Revoke or rotate credentials that were actually exposed.

## 8. Incident response

If a secret or recovery asset is exposed:

1. Stop using it.
2. Revoke/rotate through the authoritative provider.
3. Search Git history, logs, issues, screenshots, and backups for copies.
4. Remove exposure using a reviewed process.
5. Review unauthorized activity.
6. Record non-secret incident outcome and follow-up.

## 9. Periodic owner checklist

- Canonical repos reachable and important WIP checkpointed.
- Production database backup exists and latest restore test is known.
- Encrypted owner-private backup is current.
- Offline recovery copy is current.
- No plaintext secrets in Git, Drive workspace docs, or chat.
- VPS/config/process inventory is current.
- Account recovery material is independently available.
- Legacy sensitive archive retention has been reviewed.

Exact account names, credential locations, backup filenames, and recovery
procedures remain in `VIRALINMAS_OWNER`, not in this repository.
