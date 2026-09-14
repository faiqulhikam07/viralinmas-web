# VIRALINMAS — CHANGELOG

Changelog ini mencatat **milestone stabil dan perubahan penting yang sudah terverifikasi** pada ekosistem VIRALINMAS.

File ini **bukan** tempat status harian, scratchpad agent, atau daftar task aktif.  
Status kerja aktif tetap berada di `CURRENT_TASK.md` / checklist masing-masing repo.

## Aturan Penggunaan

- Catat hanya perubahan yang sudah memiliki evidence yang jelas: commit, test, review, merge, atau verifikasi owner.
- Jangan menulis klaim production/live tanpa verifikasi environment terbaru.
- Jangan masukkan secret, token, owner ID, database credential, atau data sensitif.
- Untuk task yang masih berjalan, gunakan bagian **Unreleased**.
- Setelah milestone final merge ke `main`, pindahkan ringkasan dari **Unreleased** ke bagian tanggal/milestone yang sesuai.
- Git history tetap menjadi sumber detail perubahan per commit; CHANGELOG hanya menyimpan ringkasan milestone.

## Format Entry

```text
## YYYY-MM-DD

### <Repo / Area>

- <Milestone atau perubahan stabil>
- Evidence: <commit / test / review / verifikasi owner>
- Status: DONE / VERIFIED / MERGED
```

---

## Unreleased

### viralinmas-web

- **B09C — Broadcast Delivery Parity**
  - Status: **DONE** / READY TO COMMIT.
  - HTML-safe deterministic splitting: entities atomic (`&amp;`, numeric), attributed tags preserved (`<a href="...">`), nested order correct.
  - Fail-closed validation: unsupported tags, invalid attributes, malformed HTML, bare `&`/`<` rejected before first Telegram call.
  - Oversized photo/video caption fix: media sent without `reply_markup`, button only on final text part (duplicate button bug closed).
  - Short caption compatibility preserved (media may carry `reply_markup`).
  - Evidence: 42 focused + 102 subset + 804 full backend (9 skipped); FE tsc/lint/build PASS; Sol targeted final re-review PASS.
  - Telegram live/staging/production/deploy NOT VERIFIED.

### payment-bot

- Branch development `feat/postgres-storage-cutover` sudah memuat forward-port hotfix Contact/Admin Inbox datetime.
- Sinkronisasi branch development terhadap `origin/main` sedang disiapkan sebelum checkpoint final ke `main`.
- Jangan anggap status production/live berubah hanya dari branch lokal.

### media-bot

- Source sudah berada pada `main` dan repository hygiene utama sudah committed.
- Verifikasi test suite lokal penuh masih perlu environment dependency yang benar sebelum closeout final test evidence.

### menfess

- Initial audit dan owner-access/recovery audit sudah dilakukan.
- Project belum memiliki Git repository.
- M01 Recovery + Safety Baseline belum dianggap milestone stabil sampai implementasi + test + review selesai.

---

## 2026-09-14

### viralinmas-web — B09B Broadcast Audience Parity

- **B09B final selesai dan merged ke `main`.**
- Commit final:
  - `5f26bac` — `feat(payment): complete B09B broadcast audience parity`
- Outcome yang sudah melalui gate:
  - audience `pending`;
  - audience `package`;
  - invariant `package` / `package_id`;
  - idempotency hardening;
  - PostgreSQL race handling;
  - blocklist retry safety;
  - isolated PostgreSQL migration rehearsal;
  - Alembic exact supplied-connection proof;
  - final GPT-5.6 Sol targeted review: PASS;
  - final Astra adversarial re-check: PASS.
- Original Alembic same-connection blocker dinyatakan **CLOSED**.
- Status: **DONE / MERGED / REVIEWED**.

### viralinmas-web — Owner Development Setup Docs

- Owner development setup diperbarui untuk workflow multi-PC / warnet.
- Commit:
  - `3166400` — `docs: update owner development setup`
- Dokumentasi mencakup:
  - profile VS Code `VIRALINMAS DEV`;
  - Settings Sync;
  - Kilo Code;
  - SOP PC baru / warnet;
  - secret-safety;
  - 9Router local setup dan target VPS.
- Status: **DONE / MERGED**.

---

## Milestone Stabil Sebelumnya

### viralinmas-web

- Broadcast explicit dispatch gate, worker Telegram, recipient snapshot, retry handling, dan ambiguous-delivery protections sudah menjadi bagian arsitektur aktif sebelum B09B.
- PostgreSQL shared-database control-plane, FastAPI backend, Next.js frontend, Alembic migrations, Telegram workers, dan payment/membership management merupakan baseline sistem yang sudah implemented.
- Detail historis batch lama tetap mengikuti Git history, audit docs, Master PRD, dan Master Checklist.

### payment-bot

- PostgreSQL storage convergence, runtime hardening, recovery bridge, promo/manual-sale/support storage, dan Contact/Admin Inbox datetime hotfix sudah memiliki commit history di repository.
- Hotfix Contact/Admin Inbox production:
  - original: `060eda0` — `fix(payment): handle contact inbox datetime safely`
  - forward-port development: `85c5f85` — `fix(payment): handle contact inbox datetime safely`
- Production verification harus selalu dibedakan dari source-code readiness.

### media-bot

- Broadcast delivery hardening dan control/cancellation sudah committed.
- Broadcast runtime status sudah committed.
- Repository hygiene cleanup sudah committed, termasuk penghapusan legacy/dead code yang benar-benar tidak digunakan dan `.DS_Store` dari tracking.
- Force-subscribe (`fsub`) tetap dipertahankan karena merupakan fitur aktif, bukan dead code.

---

## Jangan Dicatat Sebagai Milestone Final

Hal berikut tidak boleh dipindahkan ke bagian tanggal stabil hanya karena agent melaporkannya:

- code yang masih local-only;
- branch yang belum masuk `main`;
- test yang belum benar-benar dijalankan;
- deployment yang belum diverifikasi owner;
- production state yang hanya diasumsikan dari source code;
- hasil review yang masih `FIX`;
- task yang masih memiliki blocker terbuka.

---

## Source of Truth

Urutan referensi utama:

1. keputusan terbaru owner;
2. `README.md`;
3. `VIRALINMAS_MASTER_PRD.md`;
4. `VIRALINMAS_MASTER_CHECKLIST.md`;
5. `CURRENT_TASK.md`;
6. `ARCHITECTURE.md`;
7. `AGENTS.md`;
8. `TOOLS_OWNER.md`;
9. `VIRALINMAS_AI_OPERATING_RULES.md`;
10. source code, automated test, dan Git history sebagai evidence implementasi aktual.

`CHANGELOG.md` hanya menjadi ringkasan milestone yang sudah stabil.
