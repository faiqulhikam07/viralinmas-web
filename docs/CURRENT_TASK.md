# CURRENT TASK

**Updated:** 2026-09-18
**Sumber status:** Git/worktree (branch `main` @ `8884908`, plus pekerjaan Frontend Redesign Phase 1 yang belum di-commit). Jika docs dan Git berbeda, Git yang benar.

## DONE

- **Payment Web phase** — DONE / MERGED / STABLE ON MAIN (B05–B07 local parity, B11 E2E-staging verified, B12 production-snapshot rehearsal, B13/B14 closeout).
- **Phase 2A — Ops foundation** — DONE / MERGED / STABLE ON MAIN (`36eea63`): HealthComponent, OperationalAlert (dedupe + PostgreSQL proof), OperationalIncident, migration `a3f6c9b2d5e8`.
- **Phase 2B — Backup + restore foundation** — DONE / MERGED / STABLE ON MAIN (`b6498f3` + `00d1afd`, migration `b7c4d1e9f2a3`): pg_dump custom + SHA256 + manifest bebas-credential, retention konservatif, FilesystemBackupProvider (cloud belum), restore drill isolated dengan guard identitas. Kegagalan backup ber-couple ke alert CRITICAL.
- **Phase 2C — Operational monitoring (OPS-007..010)** — DONE / MERGED / STABLE ON MAIN (`672cc50` + `d46ca8f`):
  - OPS-007 queue health read-only + dead-letter classification (`telegram_actions`, `broadcast_jobs`, `expiry_notifications`); ambiguous delivery tidak pernah auto-retry.
  - OPS-008 disk/memory/process (stdlib only, threshold validated).
  - OPS-009 TLS/domain expiry (configured domains only, verification enabled).
  - OPS-010 release/migration drift (no Git dependency).
  - API `/operations/queues|system|tls|release` (read-only, ADMIN/OWNER) + collector `scripts/run_operations_checks.py`.
  - Runbooks: `docs/runbooks/QUEUE_FAILURE_RECOVERY.md`, `docs/runbooks/OPERATIONS_MONITORING.md`.
- **Monitor Bot V1 (MON-001..MON-009)** — DONE / MERGED / STABLE ON MAIN (`5753b9e`):
  - MON-001 skeleton: config fail-closed (`MONITOR_BOT_*`), transport injectable + token namespace sendiri, runner `scripts/run_monitor_bot.py` (`--once`, `--dry-run`, loop bersih).
  - MON-002..007 read commands `/status /bots /alerts /queues /backups /incidents` di atas existing domain services (tanpa duplicate logic); `/queues` read-only tanpa retry.
  - MON-008 notifikasi WARNING/CRITICAL dengan dedupe durable (`monitor_alert_deliveries`, migration `f3a7c9e1b5d2`): SENT tidak pernah dikirim ulang (restart-safe), FAILED/AMBIGUOUS backoff, recovery tanpa flood.
  - MON-009 `/ack alert <id>` + `/ack incident <nomor>`: reuse existing acknowledgement service, idempotent, audited atas AdminUser mapped (bukan Telegram username); stale-mapping deny terpusat.
  - MON-010 remote destructive controls: DEFERRED (tidak diimplementasikan).
- **WEB CONTROL PLANE MILESTONE CLOSEOUT** — DEVELOPMENT MILESTONE COMPLETE / DEVELOPMENT STABLE ON MAIN (`aee44c0` + `8884908`):
  - Audit batch `audit/web-milestone-closeout` (base main `aee44c0`); **production verification & deployment TIDAK diklaim**.
  - Backend: full backend **1173 passed / 16 gated skips / 0 failed**; Alembic single head `f3a7c9e1b5d2`; `alembic check` **No new upgrade operations detected**; migration chain fresh-upgrade → head dan old-head (`a1b2c3d4e5f6`) → head keduanya PASS di PostgreSQL disposable.
  - PostgreSQL disposable proofs dijalankan ulang: Phase 2A ops **7 PASS** (55446), MON-008 monitor **4 PASS** (55446), Phase 2B backup + restore drill **3 PASS** (55447→55448), B12 roundtrip **10 PASS** (55442), B11 payment **36 PASS** + retry/idempotency **7 PASS** (55443).
  - Frontend: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (30 route, static 27/27).
  - RBAC/security boundary: mutation operasional OWNER-only, backup API read-only OWNER, Monitor Bot fail-closed dan destructive command diblok, tidak ada secret literal, hanya `.env.example` yang dilacak.
  - **1 blocker terisolasi diperbaiki:** assertion head kedaluwarsa di `tests/test_payment_b12_postgres_roundtrip.py` (hardcode `a1b2c3d4e5f6`) → sekarang menurunkan head dari metadata migrasi Alembic; terverifikasi 10 PASS.
  - **Defect gated B09B diremediasi:** `tests/test_broadcast_b09b_migration_postgres.py` memakai `REVISION = "a1b2c3d4e5f6"` sementara upgrade memakai `head`.
    Sekarang head di-resolve dari metadata migrasi Alembic (`HEAD_REVISION`) dan rehearsal memakai konstanta historis yang eksplisit (`B09B_REVISION`, `PREVIOUS_REVISION`).
    Terbukti di disposable PostgreSQL 16.15 (127.0.0.1:55449, `viralinmas_b09b_test`): **B09B migration rehearsal 15 PASS** (sebelumnya 3 failed / 12 passed),
    **B09B PG 27 PASS**, **B09B guard unit 184 PASS**.
  - **Temuan penting (dibuktikan, lalu diasersi):** downgrade lintas revisi **tidak atomik**. Dengan `transaction_per_migration=True`, downgrade dari head ke
    `b04f1a2c3d4e` menjalankan dulu downgrade revisi Phase 2B (backup) + Phase 2A (ops) + MON-008 (monitor) yang masing-masing commit, baru kemudian berhenti karena guard B09B menolak.
    Hasil nyata: revision tersisa di `a1b2c3d4e5f6`, tabel `backup_records`/`health_components`/`operational_alerts`/`operational_incidents`/`monitor_alert_deliveries` sudah hilang,
    sementara kolom `broadcast_jobs.audience_package_id`, kedua constraint B09B, dan seluruh baris tetap utuh. Guard B09B hanya melindungi step-nya sendiri.
    Ini bukan bug B09B; sekarang diasersi eksplisit di rehearsal dan dicatat di `docs/architecture/DEPLOYMENT.md`.
  - Temuan kontradiksi docs diperbaiki: `docs/project/MIGRATION_PARITY.md` masih menulis B11 `IN PROGRESS / BLOCKED` dan B12 `MERGE PENDING` padahal keduanya sudah stable on main.
  - **Tidak ada** live Telegram execution, tidak ada akses/mutasi production, tidak ada deployment, tidak ada Git mutation.

## PROSES

- **FRONTEND REDESIGN PHASE 1 — Design system + App shell** — IN PROGRESS / OWNER MERGE PENDING (branch `feat/frontend-redesign-phase1` belum dibuat; pekerjaan ada di worktree `main`):
  - `reference/frontend/admincn/` dipakai **hanya sebagai visual reference lokal** (di-`.gitignore`, `reference/frontend/admincn/`); tidak ada runtime import dari folder reference.
  - Design system foundation di `frontend/app/globals.css`: token skala radius/spacing/elevation/typography, focus & interaction state, layer z-index, layout metric, semantic `--sidebar-*`, status + chart token. Palette tetap brand VIRALINMAS.
  - App shell redesign: sidebar flush setinggi layar dengan border kanan, grup nav uppercase + chevron, active state pill, topbar sticky dengan breadcrumb `section / halaman`, page body ber-`max-width`.
  - Responsive: sidebar menjadi drawer off-canvas di ≤800px (backdrop, Escape, scroll-lock, tutup otomatis saat navigasi); rail collapse + peek overlay desktop dipertahankan.
  - **Runtime source tetap frontend VIRALINMAS**; `package.json` tidak berubah, **Next.js tidak di-upgrade** (tetap `^15.2.0`, React `^19.0.0`), tidak ada dependency baru.
  - **Backend/API contract frozen**: semua route URL, `lib/api` call, auth/session, redirect, logout, dan aturan RBAC nav dipertahankan persis.
  - Validasi: `eslint` PASS, `tsc --noEmit` PASS, `next build` PASS (30 route, static 27/27); verifikasi visual desktop + mobile dan dark + light.
  - **Belum (sengaja di luar Phase 1):** dashboard detail, halaman payment, tabel, login, monitoring UI.

## BELUM

- **Production verification/deployment** — tetap NOT VERIFIED / NOT DEPLOYED (checkpoint manusia terpisah; preflight + backup + migration review).
- **Real cloud off-server connector (OPS-005 live)** — hanya foundation FilesystemBackupProvider; PRD 8.4 mewajibkan salinan off-server sebelum production.
- **Production backup scheduler/cron rollout** — deployment terpisah.
- **Production auth redesign (AUTH-003..010)** — production phase.
- **MON-010 remote destructive controls** — DEFERRED by design.
- **Frontend monitoring page** — deferred; `/operations/*` sudah read-only dan siap dikonsumsi Monitor Bot.
- **Sisa suite PostgreSQL gated** yang belum dijalankan di mesin ini (DB disposable belum diprovision): B03E, B03F, B04H, B05, B06, B07, B11 staging, B14.
  B09B sudah ditutup. Jangan provisioning stack asing hanya untuk menghapus skip.
- **Storefront publik (PUB-\*), commerce/customer portal (COM-\*), rental/fleet (RENT-\*), source sale (SRC-\*), Media Bot (MEDIA-\*), Menfess (MEN-\*)** — future scope sesuai PRD.

## NEXT

- **OWNER: review + commit/merge Frontend Redesign Phase 1** (branch `feat/frontend-redesign-phase1` masih perlu dibuat dari `main`; worktree saat ini memuat perubahan tak ter-commit: `.gitignore`, `frontend/app/globals.css`, `frontend/components/app-shell.tsx`).
- Setelah Phase 1 merge: **Frontend Redesign Phase 2** — redesign halaman detail (dashboard, payment, tabel, login) di atas design system yang sama.
- Setelah frontend, next roadmap batch: **Public Storefront / Commerce foundation** (satu batch, sesuai canonical docs). Remediasi gated B09B sudah selesai, jadi tidak ada lagi prasyarat suite gated.

## BOUNDARY

- Production: jangan sentuh tanpa izin owner; deployment adalah checkpoint terpisah.
- Telegram live: bukan gate rutin batch; hanya untuk contract kritis mendekati Web siap.
- Git mutation: owner-only; agent STOP sebelum commit/push.
- Skips gated PostgreSQL (16) tetap valid selama DB disposable domain-specific belum diprovision; jangan provisioning stack asing hanya untuk menghapus skip.
