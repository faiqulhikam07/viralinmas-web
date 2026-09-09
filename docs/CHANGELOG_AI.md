# AI Change Log

Catat batch bermakna, bukan setiap percakapan. Git history tetap menjadi
riwayat perubahan detail.

## 2026-09-10 — Transaction Decision Batch 2

Status: implemented locally; production gate remains off.

- Tambah transaction worker/finalizer contract v2.
- Tambah personal invite create/reuse via Telegram API client, delivery checkpoint, promo finalization, dan expiry-aware entitlement grant/extend.
- Tambah production worker dengan exact DB/bot allowlist dan explicit execution gate.
- Ambiguous delivery fail-closed; production worker belum dimasukkan ke PM2.
- Real PostgreSQL/staging Telegram E2E masih wajib sebelum production enablement.

## 2026-09-10 — Transaction Decision Batch 1

Status: committed locally, not pushed/deployed.

- Tambah readiness contract untuk transaction approve/reject.
- Tambah OWNER-only explicit confirmation dan audited queue-only Telegram Action.
- Tambah UI decision pada transaction detail dengan blocker dan link action.
- Tidak mengubah status transaksi dan tidak memanggil Telegram; live worker/finalizer dipisah ke Batch 2.
- Validation: 17 targeted pytest passed + Python compileall + TypeScript syntax parse.

## 2026-09-08 — Documentation consolidation

Status: menunggu review owner; belum commit/push.

- Audit seluruh Markdown web dan bot terhadap source/config/migrations/tests.
- Jadikan README master map.
- Konsolidasikan aturan AI, security, architecture, database, deployment,
  current task, handoff, decisions, dan new-computer workflow.
- Hapus prompt percakapan dan dokumen AI-agent yang duplikatif.
- Catat gap expiry-aware access pada helper bot legacy.

## 2026-09-08 — Production deployment hardening

- Shared production environment validation untuk web dan bot.
- Satu PostgreSQL diwajibkan untuk semua process.
- Backup-before-migration, same-origin frontend build, dan PM2 restart.
- Operational API readiness, clean-worktree guard, serta safe Nginx/TLS flow.

## 2026-09-08 — VIP expiry lifecycle

- Package duration dan entitlement expiry pada web.
- Effective active-access predicate pada web.
- Bot reminder H-3/H-1 dengan idempotent persistence, safe retry, stale-claim
  recovery, dan timezone label.

## Template

```text
## YYYY-MM-DD — Batch title

Status:
- Summary
- Validation
- Known issue
```
