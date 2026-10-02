# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-03 MERGED / NO ACTIVE CODING
TASK: Auth/Security checkpoint after WEB-AUTH-03
Updated: 2026-10-02
Main checkpoint: `644bde0`

## OWNER DECISIONS

- Web payment gateway = **PARKED**.
- Rental payment flow = **PARKED**.
- Source Sale payment flow = **PARKED**.
- Rental R03 remains **PARKED** on `wip/rental-r03-checkpoint`.
- Existing Rental/Source foundation stays preserved.
- Active Web direction = Auth/Security work that does not depend on payment.
- Git workflow = **branch task → CI/test → owner approve → merge main**; PR tidak wajib.
- GPT Chat/agent boleh bekerja dan push di branch task non-main dalam scope yang owner izinkan; `main`, tag/release, production, deploy, dan destructive action tetap butuh persetujuan owner eksplisit.
- Development environment rule: inspect first → reuse healthy dedicated DEV resource → provision safe DEV/test resource if missing; jangan lempar routine password/database/service bootstrap ke owner bila executor bisa menanganinya aman.

## PASSWORD / CREDENTIAL RULES

Dua konteks password harus dibedakan:

### DEV/test credential

- Jangan meminta owner berulang kali membuat/mengurus password DEV, database role, service, atau test identity untuk routine development.
- Reuse resource DEV yang sehat; bila belum ada, buat resource/credential khusus DEV/test secara aman.
- Nilai secret DEV/test tidak boleh dicommit, ditulis ke docs, atau ditampilkan di report/chat.
- Jangan memakai credential production untuk DEV.
- Untuk PostgreSQL test, utamakan disposable database pada existing DEV PostgreSQL server; `viralinmas_dev` tidak boleh disentuh destruktif.

### OWNER password untuk re-auth aplikasi

- Password OWNER adalah secret; tidak boleh disimpan di audit log, source, docs, atau output.
- Aksi sensitif yang sudah memakai fresh re-auth wajib memverifikasi password OWNER di backend; session aktif saja tidak menggantikan re-auth.
- Untuk flow anti-target-probing, re-auth harus terjadi sebelum target lookup.
- UI mengosongkan field password setelah mutation flow selesai/gagal sesuai implementasi.
- Jangan membuat bypass/default/hardcoded password.
- Jangan mengklaim seluruh platform sudah dilindungi re-auth; hanya surface yang memang sudah diimplementasikan dan dites.

## MERGED — WEB-AUTH-01

Implemented and merged:

- DB-backed admin login throttle via `admin_login_attempts`: 5 failed attempts / 5 minutes per normalized IP and username.
- PostgreSQL transaction advisory locks serialize throttle check→record/reset across workers.
- Generic invalid-login response, success resets failed attempts, no raw credential stored.
- Admin self-service active-session API:
  - `GET /api/v1/auth/sessions`
  - `POST /api/v1/auth/sessions/revoke`
  - `POST /api/v1/auth/sessions/revoke-all-others`
- Session ownership enforced server-side; current session preserved by logout-all-others; revoked/expired sessions omitted.
- Session response never exposes token/token-hash; metadata sanitized/bounded.
- Security audit events for session revoke/logout-all-others contain no password/cookie/token material.
- Admin UI `/admin/sessions`.
- Alembic migration `1a2b3c4d5e6f`.
- PostgreSQL concurrency proof included in tests.

## MERGED — WEB-AUTH-02 / AUTH-010 PARTIAL

Implemented and merged:

- Fresh OWNER password re-auth for selected sensitive ADMIN mutations.
- Re-auth throttle namespace `reauth:*`.
- Anti-target-probing contract: re-auth before target lookup where implemented.
- OWNER re-auth required for create/status ADMIN flows covered by this slice.
- ADMIN sessions revoked when ADMIN is deactivated.
- UI requires OWNER password confirmation for covered sensitive mutations and clears the password field after the flow.
- Password is not stored in audit events.

Important: `AUTH-010` remains **PARTIAL/PROSES** at platform level because fresh re-auth is not yet claimed for every high-risk operation.

## MERGED — WEB-AUTH-03 / AUTH-008 PARTIAL BASELINE

Merged into `main @ 644bde0`.

Implemented:

- Model/table `admin_permissions` with unique grant per `(admin_user_id, permission)`.
- Pilot permissions:
  - `audit.read`
  - `bots.read`
- OWNER remains superuser/bypass permission grant.
- ADMIN requires exact DB grant per request; revoke applies immediately without new session.
- `GET /api/v1/audit-logs` requires `audit.read` for ADMIN.
- Bot Registry read (`GET /bots`, detail, monitoring summary) requires `bots.read` for ADMIN.
- Bot Registry create/update remains OWNER-only.
- Existing ADMIN backfilled with two pilot read grants to preserve prior access.
- New ADMIN receives two pilot read grants by default for this baseline.
- `PATCH /api/v1/admins/{id}/permissions` is OWNER-only and requires fresh OWNER password before target lookup.
- Permission changes are audited without storing OWNER password.
- Admin Management UI has permission checkboxes for `Baca Audit Log` and `Baca Registry Bot`.
- Migration `2b3c4d5e6f70` from `1a2b3c4d5e6f`.

Validation evidence from branch before merge:

- Backend: **1704 passed / 24 skipped / 0 failed**.
- Alembic current: `2b3c4d5e6f70 (head)`.
- `alembic check`: `No new upgrade operations detected.`
- Frontend lint: PASS.
- Frontend build: PASS.
- Deployment configuration: PASS.

Meaning of `AUTH-008`: **PARTIAL/PROSES baseline**. Permission infrastructure is real and enforced on two pilot read surfaces, but the entire platform has not yet been converted to granular permission checks.

## CURRENT CHECKPOINT

- No new coding task is active after WEB-AUTH-03.
- Documentation is being synchronized so status matches actual `main` state.
- Next Auth/Security slice must start from fresh `main` on a new branch.
- Do not continue old `wip/web-auth-01-checkpoint-2026-10-02`; it is historical checkpoint only.

## POSSIBLE NEXT

Choose one small non-payment Auth/Security slice before coding:

1. Continue `AUTH-008` by converting one additional ADMIN-accessible surface group to explicit granular permission checks; or
2. Continue `AUTH-010` by covering one additional high-risk OWNER mutation with fresh re-auth, fail-closed and tested.

Do not broad-rewrite all permissions/re-auth at once.

## OTHER PROJECT STATE

- Web ↔ Payment local integration: DONE / HOLD.
- Payment Web control + UI01–UI05: DONE LOCAL / HOLD.
- Customer Portal: PROSES; shell/read APIs/Telegram login foundation exists, payment-dependent continuation remains PARKED.
- Monitoring baseline: DONE LOCAL.
- Backup: automated PostgreSQL backup + restore drill foundation exists; real off-server/cloud provider continuation remains incomplete.
- Rental R02 identity link: DONE LOCAL incl. real PostgreSQL gate; continuation PARKED.
- Source entitlement foundation: DONE LOCAL; continuation PARKED.
- MEDIA → WEB and MENFESS → WEB integration: PARKED until bot domains are ready.
- Production deploy/migration: PARKED unless owner explicitly authorizes it.
