# AI Handoff

## Ringkasan

Repository ini adalah web control plane VIRALINMAS dan deployment coordinator
untuk repository Payment Bot. PostgreSQL production adalah shared source of
truth. README adalah master map; detail ada di folder ini.

## Current state

- Payment Bot adalah baseline final business logic.
- Transaction Decision **Batch 1** sudah selesai lokal: readiness + OWNER confirmation + audited queue-only outbox + transaction detail UI.
- `payment_transaction_approve/reject` belum punya live worker/finalizer. Jangan menandai transaksi approved/rejected hanya dari API Batch 1.
- Action Batch 1 selalu `execution_enabled=false` dan `worker_ready=false`.
- Next task adalah Batch 2 worker/finalizer berdasarkan `payment-bot/services/payment_service.py`.
- PostgreSQL shared rehearsal masih memerlukan database non-production.
- Production deployment tidak dilakukan dalam batch ini.

## Hal yang wajib dipahami

- Active entitlement web:
  `status='active' AND (expires_at IS NULL OR expires_at > now())`.
- `duration_days=NULL` berarti lifetime.
- Reminder H-3/H-1 diproses Payment Bot dengan persistent idempotent claim.
- Broadcast memerlukan explicit `"SEND"` dispatch.
- Production web dan bot wajib memakai database yang sama.
- Bot masih memiliki helper entitlement legacy yang status-only; lihat
  `CURRENT_TASK.md`.

## Onboarding prompt universal

Salin prompt berikut ke AI agent baru:

```text
Anda melanjutkan repository VIRALINMAS.

Jangan langsung coding. Repository adalah source of truth, bukan percakapan
AI sebelumnya.

1. Jalankan git status, git branch --show-current, dan git log --oneline -10.
2. Baca README.md, AGENTS.md, docs/CURRENT_TASK.md, docs/AI_HANDOFF.md,
   docs/ARCHITECTURE.md, docs/DATABASE.md, docs/SECURITY.md, dan source terkait.
3. Periksa repository bot-payment jika task menyentuh shared database atau
   Telegram behavior.
4. Ringkas apa yang implemented, in progress, unknown, dan next step.
5. Jangan menampilkan atau meminta nilai secret.
6. Jangan menimpa perubahan lokal, menggunakan Git destruktif, deploy
   production, commit, atau push tanpa instruksi.
7. Bila diminta coding, buat perubahan fokus, jalankan test relevan, review
   diff, update docs terdampak, lalu laporkan gap secara jujur.
```

## Format handoff setelah task

```text
TASK:
STATUS:
CHANGED FILES:
DATABASE/MIGRATION IMPACT:
API/BEHAVIOR IMPACT:
TESTS/CHECKS:
KNOWN ISSUES:
NEXT STEP:
GIT STATUS:
COMMIT/PUSH/DEPLOY STATUS:
```

Jangan memasukkan transcript percakapan, secret, atau spekulasi roadmap.
