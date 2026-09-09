# AI Handoff

## Ringkasan

Repository ini adalah web control plane VIRALINMAS dan deployment coordinator
untuk repository Payment Bot. PostgreSQL production adalah shared source of
truth. README adalah master map; detail ada di folder ini.

## Current state

- Branch utama remote memuat expiry management dan deployment hardening.
- Working task saat dokumen ini dibuat hanya konsolidasi Markdown.
- Perubahan dokumentasi belum di-commit atau di-push karena owner ingin review.
- Warning `react-hooks/exhaustive-deps` pada detail Telegram Action telah
  diperbaiki dengan `useCallback`; lint dan production build frontend lulus.
- Backend test lokal lulus dengan database memori; test integrasi PostgreSQL
  bersama bot belum dapat dijalankan karena Docker tidak tersedia lokal.
- Jangan melanjutkan feature development tanpa instruksi baru.
- Production deployment belum dijalankan dalam task ini.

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
