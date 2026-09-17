# ChatGPT Project — Panduan Upload

Untuk project ChatGPT (GPT Chat sebagai Technical Lead), owner cukup upload /
update file dokumentasi berikut saat berubah. Source code tidak perlu diupload
jika GitHub sudah terhubung.

## Files untuk ChatGPT Project

### Global

| File | Fungsi |
|---|---|
| `VIRALINMAS_GPT_CHAT_RULES.md` | Aturan/cara kerja GPT Chat semua domain |
| `README.md` | Peta utama project |
| `AGENTS.md` | Hard rules agent |

### Web canonical

| File | Fungsi |
|---|---|
| `docs/CURRENT_TASK.md` | Task aktif |
| `docs/prd/VIRALINMAS_MASTER_PRD.md` | Product contract |
| `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` | Status portfolio |
| `docs/architecture/ARCHITECTURE.md` | Gambaran teknis |
| `docs/project/DECISIONS.md` | Keputusan terkunci |
| `docs/tools-owner/AI_OPERATING_RULES.md` | Workflow AI canonical |
| `docs/tools-owner/START_HERE.md` | Tutorial owner / setup |

### Chat context (continuity)

| File | Fungsi |
|---|---|
| `docs/chat-context/WEB.md` | Continuity chat WEB |
| `docs/chat-context/PAYMENT.md` | Continuity chat PAYMENT |
| `docs/chat-context/MEDIA.md` | Continuity chat MEDIA |
| `docs/chat-context/MENFESS.md` | Continuity chat MENFESS |
| `docs/chat-context/VPS.md` | Continuity chat VPS |

Chat-context wajib untuk continuity antar chat, tetapi source teknis aktual
tetap Git/repo/domain docs terbaru. Jika bertentangan, gunakan source terbaru
dan update context.

## JANGAN upload

- `.env` dan file berisi secret;
- token, credential, API key, SSH key;
- database, backup, dump;
- recovery material / private account data;
- isi `docs/archive/` dan `docs/audits/` (historis, tidak dibutuhkan chat).
