# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-02 IMPLEMENTED ON BRANCH — CI PENDING
TASK: WEB-AUTH-02 — Sensitive-action Re-auth Baseline
Updated: 2026-10-02
Branch: `feat/web-auth-02-sensitive-reauth`
Base: `main @ b87c7643`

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

## ACTIVE — WEB-AUTH-02

Scope sengaja kecil: **sensitive re-auth untuk mutasi akun ADMIN saja**.

Implemented on branch:

- `POST /api/v1/admins` sekarang wajib `owner_password` selain password ADMIN baru.
- `PATCH /api/v1/admins/{id}` sekarang wajib `owner_password` sebelum lookup/mutasi target.
- Password OWNER diverifikasi server-side setiap aksi; tidak ada reusable re-auth token/grant.
- Re-auth failure memakai throttle DB-backed yang sama dengan WEB-AUTH-01 tetapi identifier di-namespace `reauth:*`, sehingga tidak bercampur dengan counter login biasa.
- PostgreSQL advisory lock yang sama menjaga check→record/reset multi-worker.
- Wrong/missing proof fail closed; wrong proof tidak dapat dipakai untuk probe target admin ID.
- Password re-auth tidak masuk audit/log/identifier.
- UI `/admin/admins` menyediakan satu field konfirmasi password OWNER dan mengosongkannya setelah tiap aksi.
- Added targeted automated tests for create/status change, ownership boundary, throttle expiry, session revoke on deactivation, and secret non-persistence.
- CI workflow diperluas agar push ke `feat/**`, `fix/**`, dan `wip/**` dapat divalidasi tanpa PR.

Not claimed:

- belum melindungi semua mutation OWNER di platform;
- belum production verified/deployed;
- tidak menyentuh payment, Rental runtime, Source payment, Payment Bot, VPS, atau live Telegram.

## NEXT GATE

1. GitHub branch CI harus PASS penuh.
2. Review diff/security contract.
3. Jika PASS, tandai AUTH-010 sebagai baseline PARTIAL/PROSES (admin-management sensitive actions covered).
4. Jangan merge ke `main` sampai owner menyetujui.

## OTHER STATE

- Customer Portal: PROSES; payment-dependent continuation PARKED.
- Monitoring baseline: DONE LOCAL.
- Backup + restore drill foundation: ada; off-server/cloud provider belum final.
- Rental R02: DONE LOCAL; continuation PARKED.
- Source entitlement foundation: DONE LOCAL; continuation PARKED.
- MEDIA→WEB / MENFESS→WEB: PARKED sampai bot domain siap.
- Production deploy/migration: PARKED tanpa izin owner.
