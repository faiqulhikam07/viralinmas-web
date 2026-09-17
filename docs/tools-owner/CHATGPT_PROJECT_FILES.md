# ChatGPT Project — Panduan Upload

Untuk project ChatGPT (GPT Chat sebagai Technical Lead), owner cukup upload /
update file dokumentasi berikut saat berubah. Source code tidak perlu diupload
jika GitHub sudah terhubung.

## Files untuk ChatGPT Project

| File | Fungsi |
|---|---|
| `README.md` | Peta utama project |
| `AGENTS.md` | Hard rules agent |
| `docs/CURRENT_TASK.md` | Task aktif |
| `docs/prd/VIRALINMAS_MASTER_PRD.md` | Product contract |
| `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` | Status portfolio |
| `docs/architecture/ARCHITECTURE.md` | Gambaran teknis |
| `docs/project/DECISIONS.md` | Keputusan terkunci |
| `docs/tools-owner/AI_OPERATING_RULES.md` | Workflow AI canonical |
| `docs/tools-owner/START_HERE.md` | Tutorial owner / setup |

## JANGAN upload

- `.env` dan file berisi secret;
- token, credential, API key, SSH key;
- database, backup, dump;
- recovery material / private account data;
- isi `docs/archive/` dan `docs/audits/` (historis, tidak dibutuhkan chat).
