# VIRALINMAS Agent Rules

Berlaku untuk manusia dan AI agent yang bekerja pada repository ini. Code,
migration, tests, Git history, dan dokumentasi repository adalah continuity
layer; percakapan AI bukan source of truth.

## Source of truth

Jika informasi bertentangan, gunakan urutan berikut:

1. Keputusan terbaru owner yang dinyatakan eksplisit.
2. `docs/prd/VIRALINMAS_MASTER_PRD.md`.
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`.
4. `docs/project/CURRENT_TASK.md`.
5. `docs/project/DECISIONS.md`.
6. `docs/project/MIGRATION_PARITY.md`.
7. Dokumentasi teknis terkait.
8. Source code, migration, konfigurasi, dan automated test sebagai fakta implementasi aktual.
9. `docs/archive/` dan percakapan AI hanya sebagai referensi historis/konteks.

Dokumentasikan ketidakpastian dengan `UNKNOWN` atau `TODO: NEED TO VERIFY`.
Jangan mengubah ketidakpastian menjadi klaim implemented.

## Start of task

Sebelum mengedit:

```bash
git status
git branch --show-current
git log --oneline -10
```

Baca:

1. `AGENTS.md`
2. `docs/prd/VIRALINMAS_MASTER_PRD.md`
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`
4. `docs/project/CURRENT_TASK.md`
5. `docs/project/DECISIONS.md`
6. `docs/project/MIGRATION_PARITY.md`
7. `README.md`
8. Dokumentasi teknis dan source terkait
9. Repository `payment-bot` jika contract Payment Bot lintas-repo terdampak

Jangan otomatis pull/rebase jika terdapat perubahan lokal. Jangan mulai
implementasi sebelum memastikan pekerjaan yang sama belum ada.

## Scope dan code changes

- Pilih batch terkecil yang menyelesaikan requirement.
- Ikuti pola yang sudah ada; jangan rewrite atau refactor area tidak terkait.
- Jangan mengubah framework, dependency, public contract, schema, atau
  architecture besar tanpa persetujuan owner.
- Jangan memodifikasi generated output secara manual.
- Jangan menghapus fitur existing untuk mempermudah task.
- Bila requirement dan source bertentangan, laporkan perbedaannya.
- Perubahan lintas web/bot harus menjaga contract database yang sama.

## Contract kritis lintas repository

- Production web dan bot menggunakan satu PostgreSQL.
- Web menganggap entitlement aktif jika:
  `status='active' AND (expires_at IS NULL OR expires_at > now())`.
- `vip_packages.duration_days=NULL` berarti lifetime; selain itu 1–3650 hari.
- Reminder H-3/H-1 unik per
  `(entitlement_id, reminder_days, expires_at)`.
- Broadcast baru tetap `planned` sampai OWNER melakukan explicit dispatch.
- HTTP 429 boleh dijadwalkan retry; timeout/network ambiguity tidak boleh
  dikirim ulang otomatis tanpa bukti aman.
- Telegram live execution default-nya off pada development.

Catatan: sebagian helper bot legacy masih status-only untuk entitlement.
Jangan menyatakan contract expiry sudah konsisten penuh sebelum source bot
tersebut diverifikasi atau diperbaiki.

## Testing

Jalankan pemeriksaan yang relevan dengan perubahan.

Backend:

```bash
cd backend
.venv/bin/python -m pytest -q
.venv/bin/python -m alembic check
```

Frontend:

```bash
cd frontend
npm run lint
npm run build
```

Deployment docs/scripts:

```bash
bash -n deploy/scripts/*.sh
```

Gunakan command Python virtualenv Windows bila bekerja di Windows. Selama
iterasi, jalankan test terfokus; sebelum selesai jalankan suite area terdampak.
Jangan mengubah test hanya agar implementasi salah terlihat lulus.

## Git safety

- Jangan gunakan `git reset --hard`, `git clean -fd`, destructive checkout,
  atau force-push shared branch tanpa instruksi eksplisit.
- Jangan menimpa perubahan lokal yang bukan milik task.
- Gunakan staging path-spesifik; hindari `git add .`.
- Commit dan push hanya jika diminta oleh owner/task.
- Jangan push otomatis. Push ke branch yang dipilih owner hanya setelah checkpoint, test, dan approval owner.
- Sebelum commit/push, periksa `git diff --check`, `git diff`, dan `git status`.
- Conflict substantif harus diklarifikasi, bukan ditebak.

## Secrets dan data

Jangan mencetak, meminta lewat chat, menyimpan di dokumentasi, atau commit:

- `.env` aktual;
- bot/API/payment token;
- password dan database URL berisi credential;
- cookie/session token;
- SSH/private key;
- Telegram session;
- database dump, recovery CSV, atau data user production.

Gunakan template `.env.example` dengan nilai kosong/fake. Boleh memastikan
file/variable tersedia tanpa menampilkan nilainya. Production secret hanya
berada di environment production yang restricted.

Development dilarang menggunakan database atau `bot.db` production.

## Production

- AI boleh mengaudit dan menyiapkan deployment.
- Owner/manusia harus menyetujui dan menjalankan production deployment.
- Gunakan `deploy/scripts/preflight-production.sh` sebelum deployment.
- Jangan melemahkan execution gates, permission `web.env`, backup, migration
  checks, readiness checks, atau TLS checks.
- Operasi destruktif database memerlukan backup, rollback plan, dan persetujuan
  eksplisit.
- Redact credential dan data pribadi sebelum membagikan log.

## Documentation dan handoff

Update hanya dokumen yang terdampak:

- status implementasi/batch: `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`;
- status/task aktif: `docs/project/CURRENT_TASK.md`;
- audit batch: `docs/audits/`;
- behavior/architecture: dokumentasi teknis/domain terkait;
- keputusan penting: `docs/project/DECISIONS.md`;
- Master PRD hanya bila arah produk, architecture, scope, role, security, atau model bisnis berubah.

Handoff harus menyebut scope, changed files, migration/API impact, tests,
known issues, next step, dan Git status. Jangan mengklaim `DONE` bila validasi
belum selesai.

## Switching sessions or AI agents

Sesi atau agent baru harus menjalankan prosedur start-of-task dan membaca
repository. Tidak perlu menyalin seluruh percakapan lama. Simpan continuity
dalam Git history, Master PRD, Master Checklist, CURRENT_TASK, DECISIONS,
audit, source code, dan tests.

## Definition of done

- Requirement dan scope dipahami.
- Implementasi fokus dan existing behavior dipertahankan.
- Relevant tests/lint/build lulus atau gap dilaporkan.
- Diff direview dan tidak membawa secret/data sensitif.
- Dokumentasi yang terdampak diperbarui.
- Status Git dan hal yang belum diverifikasi dilaporkan secara akurat.
- Commit/push/deploy hanya dilakukan sesuai instruksi owner.

## Owner Working Style

Owner adalah solo junior developer.

Optimalkan task untuk:

- clarity;
- reviewability;
- safety;
- incremental progress;
- PowerShell copy-paste-safe execution;
- evidence-first verification.

Jangan default ke dua ekstrem:

- jangan memecah semua perubahan menjadi langkah mikro yang melelahkan;
- jangan blind rewrite area besar yang tidak terkait.

Default batch: satu feature slice / sekitar 2–5 file terkait. Patch lebih besar
boleh hanya jika scope coherent, testable, dan tidak mengubah area unrelated.

Owner paling nyaman dengan pola:

```text
GPT memberi command
→ owner copy-paste di VS Code/PowerShell
→ owner kirim output
→ GPT menilai PASS/FAIL dari evidence
→ lanjut checkpoint berikutnya
```

Jika GPT perlu membaca file lokal penuh yang belum tersedia di GitHub/chat,
minta owner **upload file penuh**. Jangan meminta `Get-Content` file panjang
jika upload lebih praktis.

Prioritaskan kualitas dan ketelitian daripada kecepatan.

Selalu bedakan:

- CODED;
- AUTOMATED TESTED;
- LOCAL PASS;
- STAGING PASS;
- PRODUCTION VERIFIED.

Setiap checkpoint wajib melaporkan:

- SUDAH;
- PROSES;
- BELUM.

Jangan menggunakan `git add .`.

Jangan sentuh production, secret, Telegram live, atau production database tanpa
approval owner.

## AI Authority and Executor Policy

**GPT Chat adalah primary technical lead dan source of truth.** GPT Chat
menentukan roadmap, scope, risiko, executor, model Kilo/9Router, acceptance
criteria, validation policy, dan keputusan FIX/PASS/COMMIT/NEXT. GPT Chat tidak
otomatis menjadi coding executor.

**Kilo Code adalah primary local coding agent.** Kilo menerima bounded prompt
untuk satu feature slice/batch dan mengerjakan inspeksi, implementasi, targeted
test, serta local validation. Kilo tidak boleh memperluas scope, deploy,
mengakses production, commit/push tanpa izin eksplisit, atau mereset/clean/
restore perubahan owner.

**ChatGPT Work adalah special heavy executor**, bukan default dan bukan
otomatis lebih baik dari Kilo. Gunakan hanya untuk audit besar, multi-service,
architecture sulit, payment/security/concurrency/idempotency, atau pekerjaan
yang membutuhkan autonomous execution panjang.

**GitHub Copilot adalah light/mechanical executor** untuk autocomplete,
repetitive code, CSS, docs, rename, wiring sederhana, dan test kecil. Jangan
menyerahkan payment consistency, concurrency, recovery, migration production,
atau security-critical backend hanya kepada Copilot.

**Owner adalah final authority** untuk commit, push, merge, deploy, production
database/Telegram/payment, secrets, dan destructive actions. Jika rekomendasi
agent bertentangan dengan scope GPT Chat, hentikan pekerjaan dan kembalikan
konflik ke GPT Chat.

Decision table dan model policy:
[`docs/tools-owner/TOOLS_OWNER.md`](docs/tools-owner/TOOLS_OWNER.md).
Keamanan dan recovery owner:
[`docs/tools-owner/OWNER_SECURITY_RECOVERY.md`](docs/tools-owner/OWNER_SECURITY_RECOVERY.md).

## Chat / Work / VS Code Responsibilities

### GPT Chat — Technical Lead / Orchestrator / Reviewer

Tugas:

- membaca source of truth;
- audit/review architecture dan implementation;
- review GitHub/commit jika tersedia;
- membaca file upload jika perubahan masih lokal/untracked;
- menentukan batch, exact scope, acceptance criteria, dan test;
- memberi PowerShell copy-paste-ready untuk owner;
- menganalisis output command/test/diff;
- menentukan PASS/FAIL dan next checkpoint;
- review sebelum commit/push.

Chat tidak boleh menganggap local edit/test/commit/push terjadi tanpa evidence.

Jika source lokal penuh dibutuhkan dan belum dipush, prefer meminta upload file
daripada meminta owner paste file panjang melalui terminal.

### GPT Work — Special Heavy Executor

Work dipakai hanya jika GPT Chat menilai kompleksitas dan risiko membenarkannya.

Tugas:

- membaca docs/source lokal;
- cek Git status/history;
- menjaga perubahan lokal existing;
- edit hanya exact scope;
- menjalankan targeted test + related regression;
- menjalankan `git diff --check`;
- inspect diff/status;
- update CURRENT_TASK hanya sesuai evidence;
- mengembalikan hasil untuk review owner/GPT Chat.

Work tidak boleh:

- broaden scope;
- membuat keputusan architecture besar sendiri;
- reset/overwrite local changes;
- `git add .`;
- commit/push otomatis;
- deploy;
- production DB;
- Telegram live;
- membuka atau menampilkan secret.

Jika menemukan architecture ambiguity atau safety risk, Work harus STOP dan
mengembalikan temuan ke Chat/owner.

### VS Code / Owner

Owner memegang:

- terminal;
- manual inspection;
- Git staging;
- commit;
- push;
- approval operasi risky/production.

### GitHub

GitHub adalah:

- source history;
- remote checkpoint;
- continuity layer;
- review target setelah push.

Hindari dua executor melakukan Git write bersamaan.

## Fresh PC / Warnet

Bootstrap owner ada di:

`docs/tools-owner/START_HERE.md`

AI operating rules ada di:

`docs/tools-owner/VIRALINMAS_AI_OPERATING_RULES.md`

Fresh PC harus clone dari remote checkpoint terbaru. Karena itu perubahan lokal
penting harus di-commit/push sebelum owner berpindah komputer.

Setelah clone/setup:

- Chat digunakan untuk orientasi, planning, audit, dan review;
- Work dapat digunakan untuk eksekusi lokal satu batch jika tersedia;
- bila Work limit, Chat + VS Code tetap menjadi workflow fallback;
- commit/push tetap setelah owner checkpoint.

Never claim local edits, tests, commits, pushes, staging, or production success
without direct evidence from local files, command output, Git history, remote
repository, or the environment actually being verified.
