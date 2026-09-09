# Start Here

Panduan memulai VIRALINMAS dari komputer baru atau workspace sementara.

## 1. Software

- Git
- Python 3.12
- Node.js dan npm
- Docker Desktop/Engine dengan Compose
- Editor atau AI coding agent pilihan

Cek:

```bash
git --version
python3.12 --version
node --version
npm --version
docker --version
docker compose version
```

Di Windows, Python launcher dapat dicek dengan `py -3.12 --version`.

## 2. Clone repository

```bash
git clone https://github.com/faiqulhikam07/viralinmas-web.git
git clone https://github.com/faiqulhikam07/bot-payment.git
cd viralinmas-web
```

Simpan keduanya sebagai sibling directories jika ingin memakai deployment
layout lokal yang mudah dipahami.

## 3. Periksa Git dan dokumentasi

```bash
git status
git branch --show-current
git log --oneline -10
```

Baca `README.md`, `AGENTS.md`, `docs/CURRENT_TASK.md`, dan
`docs/AI_HANDOFF.md` sebelum coding.

## 4. Setup development web

### Windows PowerShell

```powershell
Set-Location viralinmas-web
.\scripts\setup-dev.ps1
```

### Manual

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.local.example frontend/.env.local
docker compose up -d postgres
python3.12 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
(cd frontend && npm ci)
(cd backend && .venv/bin/python -m alembic upgrade head)
```

Windows Python path: `backend\.venv\Scripts\python.exe`.

## 5. Development secrets vs production secrets

Development values:

- hanya untuk database/container lokal;
- boleh dibuat dari `.env.example`;
- tidak boleh memakai token atau database production;
- tetap tidak boleh di-commit.

Production values:

- hanya berada pada restricted production environment;
- jangan disalin ke laptop umum, repository, AI prompt, screenshot, atau
  dokumen;
- jangan diperlukan untuk coding biasa.

## 6. Jalankan aplikasi

Backend:

```bash
cd backend
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Frontend pada terminal lain:

```bash
cd frontend
npm run dev
```

Buka `http://localhost:3000`; health API tersedia di
`http://localhost:8000/api/v1/health`.

## 7. Setup Payment Bot

Ikuti README repository bot. Untuk development tanpa Telegram live operation,
gunakan environment development dan storage lokal. Jangan mengisi token
production pada komputer sementara.

## 8. Buka AI agent

Berikan prompt onboarding dari `docs/AI_HANDOFF.md`. Minta agent membaca Git,
docs, dan source sebelum mengubah file. Jangan kirim secret ke percakapan.

## 9. Workflow kerja

```text
sync dan inspect
-> pilih task kecil
-> buat branch
-> edit
-> test
-> review diff
-> update docs terkait
-> commit/push jika memang diminta
```

Jangan gunakan percakapan agent lama sebagai satu-satunya handoff.

## 10. Testing

```bash
cd backend
.venv/bin/python -m pytest -q
.venv/bin/python -m alembic check
```

```bash
cd frontend
npm run lint
npm run build
```

## 11. Commit dan push

Lakukan hanya ketika task/owner meminta:

```bash
git diff --check
git diff
git status
git add <path-yang-sudah-direview>
git commit -m "<type>: <summary>"
git push -u origin <branch>
```

Jangan gunakan `git add .`, jangan push langsung ke `main`, dan jangan commit
`.env` atau runtime data.

## 12. Pindah komputer atau AI agent

Sebelum meninggalkan workspace:

1. Jalankan relevant tests.
2. Review `git diff` dan `git status`.
3. Update `CURRENT_TASK.md` dan `AI_HANDOFF.md`.
4. Commit/push hanya jika disetujui.
5. Catat hal yang belum diuji dan next step.

Pada komputer baru, clone/pull lalu ulangi bagian 3.

## 13. Komputer teman atau komputer umum

Pilihan paling aman adalah tidak memakai komputer umum untuk repository
private atau akun penting. Jika benar-benar diperlukan:

- jangan salin production secret, SSH private key, Telegram session, atau
  database dump;
- gunakan credential sementara/minimum-scope;
- jangan mengaktifkan password manager atau browser sync;
- jangan mencentang "remember me";
- pastikan pekerjaan sudah aman di remote sebelum cleanup.

Setelah selesai:

1. Logout GitHub, AI agent, editor, dan browser.
2. Revoke credential sementara jika dibuat.
3. Hapus `.env`, virtualenv, persistence, repository checkout, dan download.
4. Kosongkan trash/recycle bin.
5. Hapus browser profile/session yang dipakai.
6. Dari perangkat tepercaya, periksa active sessions dan revoke bila perlu.
