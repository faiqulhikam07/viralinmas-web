# ChatGPT Project Files

Gunakan daftar minimum ini untuk GPT Chat sebagai Technical Lead. Jika GitHub
connector tersedia, source dan status repo dibaca on demand; jangan upload
duplikat seluruh repository.

## Global / canonical

- `VIRALINMAS_GPT_CHAT_RULES.md`
- `docs/prd/VIRALINMAS_MASTER_PRD.md`
- `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`
- `docs/architecture/ARCHITECTURE.md`
- `docs/project/DECISIONS.md`
- `docs/tools-owner/AI_OPERATING_RULES.md`
- `docs/tools-owner/START_HERE.md`

`AI_OPERATING_RULES.md` adalah satu-satunya canonical home untuk exact
provider/model/9Router combo.

## Continuity

- `docs/chat-context/WEB.md`
- `docs/chat-context/PAYMENT.md`
- `docs/chat-context/MEDIA.md`
- `docs/chat-context/MENFESS.md`
- `docs/chat-context/VPS.md`

Chat-context hanya continuity ringkas. Ia tidak menggantikan repo/Git state,
source/tests, CURRENT_TASK, atau canonical product/architecture documents.

## Jika GitHub connector tersedia

Tidak perlu upload manual semua README, AGENTS, CURRENT_TASK, source, tests,
CHANGELOG, audit, atau archive. GPT dapat mengambil file repository yang
dibutuhkan saat review. CURRENT_TASK domain tetap dibaca dari repo untuk
checkpoint dinamis.

## Jangan upload

- env atau credential;
- API key, token, password, cookie, SSH key, atau Telegram session;
- database, dump, backup, log, atau user data;
- private account/identifier/recovery material;
- audit/archive massal;
- source snapshot yang hanya menduplikasi GitHub.
