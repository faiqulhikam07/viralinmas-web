# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-03 / AUTH-008 PASS ON BRANCH — READY FOR OWNER MERGE
TASK: Granular ADMIN Permission Baseline
Updated: 2026-10-02
Branch: `feat/web-auth-03-admin-permissions`
Base: `main @ 91aaed9d`
Validated implementation head: `f93d45fe`

## OWNER DECISIONS

- Web payment gateway, Rental payment, dan Source Sale payment = **PARKED**.
- Rental R03 tetap PARKED di `wip/rental-r03-checkpoint`.
- Active Web direction = Auth/Security non-payment.
- Workflow Git: branch task → CI → review → merge ke `main` hanya setelah owner setuju. PR tidak diperlukan.
- Active checkpoint cukup di `docs/CURRENT_TASK.md`; jangan membuat report Markdown per batch.

## DONE — WEB-AUTH-01 + WEB-AUTH-02

- WEB-AUTH-01 merged: DB-backed login throttle, PostgreSQL advisory lock, session list/revoke/logout-all-others, Admin Sessions UI.
- WEB-AUTH-02 merged ke `main @ 91aaed9d`: fresh OWNER re-auth untuk create/status ADMIN, anti-target-probing, re-auth throttle `reauth:*`, session revoke saat ADMIN dinonaktifkan, dan konfirmasi password OWNER di UI.

## PASS ON BRANCH — WEB-AUTH-03 / AUTH-008

Scope sengaja kecil dan fail-closed: **granular permission baseline untuk ADMIN**, tanpa menyentuh payment/Rental/Source.

Implemented:

- Model/table baru `admin_permissions` dengan unique grant per `(admin_user_id, permission)`.
- Pilot permission:
  - `audit.read`
  - `bots.read`
- OWNER tetap superuser/bypass permission grant.
- ADMIN harus memiliki exact DB grant pada setiap request; permission yang dicabut berlaku langsung tanpa membuat session baru.
- `GET /api/v1/audit-logs` memerlukan `audit.read` untuk ADMIN.
- Bot Registry read (`GET /bots`, detail, monitoring summary) memerlukan `bots.read` untuk ADMIN.
- Bot Registry create/update tetap OWNER-only.
- Existing ADMIN dibackfill dua pilot read grant saat migration agar rollout tidak memutus akses yang sebelumnya sudah ada.
- ADMIN baru mendapat dua pilot read grant secara default pada baseline ini.
- `PATCH /api/v1/admins/{id}/permissions` OWNER-only dan wajib fresh OWNER password **sebelum** target lookup, sehingga kontrak anti-probing WEB-AUTH-02 tetap dipertahankan.
- Perubahan permission dicatat ke audit log tanpa menyimpan password OWNER.
- UI Admin Management menyediakan checkbox `Baca Audit Log` dan `Baca Registry Bot`; field password OWNER yang sama dipakai untuk mutation sensitif dan dikosongkan sesudah aksi.
- Migration: `2b3c4d5e6f70` dari `1a2b3c4d5e6f`.

Validation evidence:

- GitHub CI run **151**: **PASS penuh**.
- Backend: **1704 passed / 24 skipped / 0 failed**.
- Alembic current: `2b3c4d5e6f70 (head)`.
- `alembic check`: `No new upgrade operations detected.`
- Frontend lint: PASS.
- Frontend build: PASS.
- Deployment configuration: PASS.

AUTH-008 meaning after this slice: **PROSES / PARTIAL baseline**. Permission infrastructure sudah nyata dan enforced untuk dua read surface pilot, tetapi belum berarti seluruh platform sudah memiliki granular permission.

Not claimed:

- belum mengonversi seluruh ADMIN-accessible endpoint ke granular permission;
- sidebar/navigation belum diklaim permission-aware; server tetap enforcement authority;
- belum production verified/deployed;
- tidak menyentuh payment, Rental runtime/payment, Source payment, Payment Bot, VPS, atau live Telegram.

## NEXT

1. Owner review/approve merge WEB-AUTH-03 ke `main`.
2. Setelah merge, pilih satu slice Auth/Security non-payment berikutnya dari fresh `main`.
3. Jika melanjutkan AUTH-008, konversi surface ADMIN berikutnya secara eksplisit satu kelompok kecil per batch; jangan broad permission rewrite sekaligus.

## OTHER STATE

- Customer Portal: PROSES; payment-dependent continuation PARKED.
- Monitoring baseline: DONE LOCAL.
- Backup + restore drill foundation: ada; off-server/cloud provider belum final.
- Rental R02: DONE LOCAL; continuation PARKED.
- Source entitlement foundation: DONE LOCAL; continuation PARKED.
- MEDIA→WEB / MENFESS→WEB: PARKED sampai bot domain siap.
- Production deploy/migration: PARKED tanpa izin owner.
