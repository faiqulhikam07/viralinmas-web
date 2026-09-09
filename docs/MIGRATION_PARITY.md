# Payment Bot -> Web Migration Parity

Status ini mengikuti `payment-bot` sebagai baseline final business logic.

## Selesai / tersedia

- Shared PostgreSQL model dan Alembic migration.
- Payment monitoring, users, packages, memberships, channels, settings.
- Telegram action/outbox dan membership worker.
- Broadcast template/job/worker.
- `main_caption` Payment Settings tersedia melalui API dan UI.
- Talent Payment Bot (`payment_bot_admins`) punya API/UI terpisah dari akun ADMIN website.

## Sedang dipersiapkan

- Transaction approve/reject saga. Jangan implement sebagai perubahan status saja.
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
