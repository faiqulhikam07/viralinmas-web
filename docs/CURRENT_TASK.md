# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-02 PASS ON BRANCH — READY FOR OWNER MERGE
TASK: WEB-AUTH-02 — Sensitive-action Re-auth Baseline
Updated: 2026-10-02
Branch: `feat/web-auth-02-sensitive-reauth`
Base: `main @ b87c7643`
Latest validated branch head before this docs-only checkpoint: `1b933885`

## OWNER DECISIONS

- Web payment gateway, Rental payment, dan Source Sale payment = **PARKED**.
- Rental R03 tetap PARKED di `wip/rental-r03-checkpoint`.
- Rental/Source foundation dipertahankan.
- Active Web direction = Auth/Security non-payment.
- DEV rule: cek dulu → reuse resource DEV sehat → buat DEV/test khusus bila belum ada; jangan lempar routine credential/bootstrap ke owner.
- Workflow Git: branch task → CI → review → merge ke `main` hanya setelah owner setuju. PR tidak diperlukan.

## DONE — WEB-AUTH-01

Merged ke `main` sebagai `b87c7643` setelah CI penuh PASS.

- DB-backed login throttle 5 gagal / 5 menit per normalized IP + username.
- PostgreSQL advisory locks menutup race multi-worker.
- Self-service active sessions + revoke + logout-all-others.
- Token/hash tidak diekspos; user-agent disanitasi.
- Admin sessions UI.
- Migration `1a2b3c4d5e6f`.
- GitHub CI run 141: Backend PASS, Frontend PASS, Deployment configuration PASS.

Baseline CI portability defects juga sudah diperbaiki sebelumnya pada `main` (`834f7fa`): analytics month boundary, backup test portability, dan deploy validation.

## PASS ON BRANCH — WEB-AUTH-02

Scope sengaja kecil: **sensitive re-auth untuk mutasi akun ADMIN saja**.

Implemented and reviewed on branch:

- `POST /api/v1/admins` sekarang wajib `owner_password` selain password ADMIN baru.
- `PATCH /api/v1/admins/{id}` sekarang wajib `owner_password` sebelum lookup/mutasi target.
- Password OWNER diverifikasi server-side setiap aksi; tidak ada reusable re-auth token/grant.
- Re-auth failure memakai throttle DB-backed yang sama dengan WEB-AUTH-01 tetapi identifier di-namespace `reauth:*`, sehingga tidak bercampur dengan counter login biasa.
- PostgreSQL advisory lock yang sama menjaga check→record/reset multi-worker.
- Wrong/missing proof fail closed; wrong proof tidak dapat dipakai untuk probe target admin ID.
- OWNER credential tidak diberi Pydantic length validation yang dapat memantulkan rejected input pada validation error; wrong proof tetap menghasilkan generic 403.
- Password re-auth tidak masuk audit/log/identifier.
- Menonaktifkan ADMIN merevoke semua session non-revoked milik ADMIN melalui ORM state sebelum commit.
- UI `/admin/admins` menyediakan satu field konfirmasi password OWNER dan mengosongkannya setelah tiap aksi.
- Targeted automated tests mencakup create/status change, OWNER/ADMIN boundary, throttle expiry, session revoke on deactivation, dan secret non-persistence.
- Test harness dipisahkan dari cookie/session parsing karena WEB-AUTH-01 sudah menguji authentication layer; WEB-AUTH-02 fokus pada re-auth mutation contract.
- CI workflow diperluas agar push ke `feat/**`, `fix/**`, dan `wip/**` dapat divalidasi tanpa PR.

Validation evidence:

- GitHub CI run **145** on branch: **PASS penuh**.
- Backend: **1700 passed / 24 skipped / 0 failed**.
- Alembic current: `1a2b3c4d5e6f (head)`.
- `alembic check`: `No new upgrade operations detected.`
- Frontend lint: PASS.
- Frontend build: PASS.
- Deployment configuration: PASS.

AUTH-010 meaning after this batch: **PROSES / PARTIAL baseline** — admin-management sensitive mutations are covered, but this must not be described as protection for every high-risk OWNER mutation across the platform.

Not claimed:

- belum melindungi semua mutation OWNER di platform;
- belum production verified/deployed;
- tidak menyentuh payment, Rental runtime, Source payment, Payment Bot, VPS, atau live Telegram.

## NEXT

1. Owner decides whether WEB-AUTH-02 branch is merged into `main`.
2. After merge, continue another small non-payment Auth/Security slice from fresh `main`.
3. Candidate next scope: map high-risk OWNER mutations and extend re-auth only to clearly selected operations, or move to granular admin permissions (`AUTH-008`) if owner prefers.
4. Do not broaden sensitive-action coverage silently; each protected mutation must be explicit and tested.

## OTHER STATE

- Customer Portal: PROSES; payment-dependent continuation PARKED.
- Monitoring baseline: DONE LOCAL.
- Backup + restore drill foundation: ada; off-server/cloud provider belum final.
- Rental R02: DONE LOCAL; continuation PARKED.
- Source entitlement foundation: DONE LOCAL; continuation PARKED.
- MEDIA→WEB / MENFESS→WEB: PARKED sampai bot domain siap.
- Production deploy/migration: PARKED tanpa izin owner.
