# Payment Bot -> Web Migration Parity

Status ini mengikuti `payment-bot` sebagai baseline final business logic.

## Selesai / tersedia

- Shared PostgreSQL model dan Alembic migration.
- Payment monitoring, users, packages, memberships, channels, settings.
- Telegram action/outbox dan membership worker.
- Broadcast template/job/worker.
- `main_caption` Payment Settings tersedia melalui API dan UI.
- Talent Payment Bot (`payment_bot_admins`) punya API/UI terpisah dari akun ADMIN website.
- Transaction decision Batch 1: readiness API, OWNER-only explicit `APPROVE`/`REJECT`, audited outbox, dan UI detail transaksi.
- Transaction decision Batch 2: worker/finalizer contract v2, exact transaction items, personal/static access, delivery checkpoint, approved/rejected finalization, promo finalization, expiry-aware entitlement, dan production safety gates. Development tetap non-live.
- Transaction recovery B03A/B: ambiguous retry guard dan recovery readiness selesai. B03C+D OWNER API/manual resolution CODED / LOCAL PASS (automated), 139 related tests passed; belum commit/push. Endpoint menyimpan recovery + audit atomik dan tidak mengirim Telegram; DELIVERED memberi satu claim finalisasi tanpa resend. Detail: [audit B03C+D](../audits/BATCH_03CD_TRANSACTION_RECOVERY_AUDIT.md).

## Sedang dipersiapkan

- B03E disposable PostgreSQL/Telegram staging harness sebelum production enablement; JSONB, row locks, concurrency, retry cap, dan crash recovery belum diverifikasi.
- Final PostgreSQL migration rehearsal dari snapshot production terbaru.
- Shared schema/user/payment roundtrip pada database development/staging.

## Belum dipindahkan penuh

- Promo management UI/API owner.
- Manual sale/claim action workflow.
- Support reply/close/reopen.
- Rejoin approval/recovery queue.
- Package/channel destructive delete policy.

## Hold sampai parity Payment Bot selesai

- Marketplace customer-facing.
- Payment gateway publik.
- Customer portal.
- Multi-bot expansion.

## Transaction approval rule

Web tidak boleh menganggap transaksi selesai hanya karena `status=approved`. Approval harus mempertahankan contract final Payment Bot: provisioning/reuse access, delivery Telegram yang retry-safe, entitlement grant/extend, promo finalization, audit, dan idempotency.

## Audit setelah Transaction Decision Batch 2

Prioritas berikutnya:
1. **Checkpoint B03C+D lalu B03E staging harness** — manual recovery sudah LOCAL PASS (automated); E2E PostgreSQL/Telegram non-production belum.
2. PostgreSQL migration rehearsal + shared schema/user/payment roundtrip.
3. Promo management owner API/UI.
4. Manual sale/claim actions.
5. Support reply/close/reopen.
6. Rejoin approval/recovery queue.
7. Package/channel destructive delete policy.

Batas safety Batch 2:
- Development action `worker_ready=true` tetapi `execution_enabled=false`.
- Production execution memerlukan tiga gate + expected bot ID + exact DB allowlist + CLI `--execute-production`.
- Worker tidak dimasukkan ke PM2 default pada batch ini.
- `package_type=vs` tetap diblokir dari flow approval Payment Bot.
- approval tetap diblokir bila `transaction_items` kosong; fuzzy mapping tidak diperbolehkan.
- ambiguous Telegram delivery tidak auto-resend dan memerlukan recovery manual.
