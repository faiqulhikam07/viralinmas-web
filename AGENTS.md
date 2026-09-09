# VIRALINMAS Agent Rules

Berlaku untuk manusia dan AI agent yang bekerja pada repository ini. Code,
migration, tests, Git history, dan dokumentasi repository adalah continuity
layer; percakapan AI bukan source of truth.

## Source of truth

Jika informasi bertentangan, gunakan urutan berikut:

1. Implementasi dan konfigurasi aktual.
2. Alembic migrations dan model database.
3. Tests dan CI.
4. `docs/project/DECISIONS.md`.
5. `docs/project/CURRENT_TASK.md` dan dokumentasi detail.
6. `README.md`.
7. Percakapan atau ingatan AI.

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

1. `README.md`
2. `AGENTS.md`
3. `docs/project/CURRENT_TASK.md`
4. `docs/AI_HANDOFF.md`
5. Dokumen domain dan source terkait
6. Status repository `bot-payment` jika contract lintas-repo terdampak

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
- Jangan push langsung ke `main`.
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

- status/task: `docs/project/CURRENT_TASK.md`;
- handoff: `docs/AI_HANDOFF.md`;
- behavior/architecture: dokumen domain terkait;
- keputusan penting: `docs/project/DECISIONS.md`;
- ringkasan batch: `docs/CHANGELOG_AI.md`.

Handoff harus menyebut scope, changed files, migration/API impact, tests,
known issues, next step, dan Git status. Jangan mengklaim `DONE` bila validasi
belum selesai.

## Switching AI agents

Agent baru harus menjalankan prosedur start-of-task dan membaca repository.
Agent lama tidak perlu menyalin seluruh percakapan; simpan fakta penting dalam
Git, docs, tests, dan handoff. Prompt onboarding tersedia di
`docs/AI_HANDOFF.md`.

## Definition of done

- Requirement dan scope dipahami.
- Implementasi fokus dan existing behavior dipertahankan.
- Relevant tests/lint/build lulus atau gap dilaporkan.
- Diff direview dan tidak membawa secret/data sensitif.
- Dokumentasi yang terdampak diperbarui.
- Status Git dan hal yang belum diverifikasi dilaporkan secara akurat.
- Commit/push/deploy hanya dilakukan sesuai instruksi owner.
