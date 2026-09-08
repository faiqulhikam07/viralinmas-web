# VIRALINMAS — AI AGENT OPERATING SYSTEM

## TUJUAN

VIRALINMAS menggunakan sistem multi-AI-agent.

Tujuan utamanya:

- Bisa berpindah AI Agent kapan saja.
- Bisa berpindah komputer kapan saja.
- Tidak bergantung pada satu AI.
- Tidak kehilangan context project.
- Tidak membocorkan password/token/API key.
- Project tetap bisa dilanjutkan dari GitHub.

PRINSIP UTAMA:

> GitHub = Source of Truth.
>
> Dokumentasi project = Memory project.
>
> AI Agent = Worker.
>
> Komputer = Workspace sementara.

---

# 1. SOURCE OF TRUTH

Source of Truth utama:

GitHub Repository

Jangan menjadikan:

- ChatGPT conversation
- Claude conversation
- Gemini conversation
- Antigravity conversation
- Cursor conversation

sebagai memory utama project.

Percakapan AI hanya temporary context.

Context permanen harus disimpan di repository.

---

# 2. AI AGENT YANG DIGUNAKAN

## PRIMARY

Google Antigravity

Role:

- primary coding agent
- feature development
- debugging
- browser testing
- multi-file implementation
- autonomous coding

---

## SECONDARY

OpenAI Codex

Role:

- code review
- debugging
- refactoring
- security review
- alternative implementation

---

Claude Code

Role:

- architecture review
- complex reasoning
- refactoring
- security analysis

---

Gemini CLI

Role:

- terminal coding
- project inspection
- debugging
- second opinion
- temporary computer workflow

---

Cursor

Role:

- alternative AI IDE
- Agent Mode
- Plan Mode
- Debugging
- daily development

---

# 3. PERAN MASING-MASING

Antigravity
→ Builder utama

Codex
→ Reviewer / Builder alternatif

Claude Code
→ Architecture / Deep Review

Gemini CLI
→ Terminal / Second Opinion

Cursor
→ Alternative IDE

GitHub
→ Source of Truth

---

# 4. STRUKTUR DOKUMENTASI

Repository minimal harus memiliki:

README.md

AGENTS.md

docs/

├── PROJECT_CONTEXT.md
├── ARCHITECTURE.md
├── DATABASE.md
├── SECURITY.md
├── DEPLOYMENT.md
├── CURRENT_TASK.md
├── AI_HANDOFF.md
├── CHANGELOG_AI.md
├── DECISIONS.md
└── START_HERE.md

---

# 5. FUNGSI SETIAP FILE

README.md

Menjelaskan project secara umum.

Berisi:

- tujuan project
- fitur
- technology stack
- cara menjalankan
- struktur project
- link dokumentasi penting

---

AGENTS.md

Aturan untuk semua AI Agent.

Berisi:

- aturan coding
- aturan Git
- aturan security
- aturan testing
- aturan perubahan file
- aturan handoff
- hal yang dilarang AI

---

PROJECT_CONTEXT.md

Menjelaskan:

- project ini apa
- tujuan bisnis
- user
- fitur utama
- business logic
- status project

---

ARCHITECTURE.md

Menjelaskan:

- frontend
- backend
- database
- API
- service
- integration
- deployment architecture

---

DATABASE.md

Menjelaskan:

- database
- tabel
- field
- relasi
- migration
- database rules

---

SECURITY.md

Menjelaskan:

- authentication
- authorization
- environment variables
- secret management
- production security
- deployment security

---

DEPLOYMENT.md

Menjelaskan:

- development
- staging
- production
- VPS
- deployment
- rollback
- backup

---

CURRENT_TASK.md

Menunjukkan kondisi pekerjaan TERKINI.

Harus selalu diperbarui.

Format:

TASK AKTIF

STATUS

PEKERJAAN TERAKHIR

PEKERJAAN BELUM SELESAI

BLOCKER

NEXT STEP

---

AI_HANDOFF.md

Digunakan ketika berpindah AI Agent.

Berisi:

- pekerjaan terakhir
- file yang berubah
- perubahan yang dilakukan
- test
- error
- masalah
- next step

---

CHANGELOG_AI.md

Riwayat pekerjaan AI Agent.

Contoh:

Tanggal
Agent
Task
Files
Result

---

DECISIONS.md

Menyimpan keputusan penting.

Contoh:

- kenapa memakai database tertentu
- kenapa memilih architecture tertentu
- alasan memilih library
- keputusan security
- keputusan deployment

---

START_HERE.md

Catatan pribadi untuk developer.

Berisi:

- cara memulai project di komputer baru
- software yang diperlukan
- cara clone
- cara setup environment
- cara menjalankan project
- cara memulai AI Agent
- cara mengakhiri pekerjaan
- cara membersihkan komputer sementara

---

# 6. SECURITY RULE

JANGAN PERNAH commit:

.env

password

API key

bot token

database password

payment secret

SSH private key

private key

session token

credential

production secret

Gunakan:

.env.example

sebagai template.

Contoh:

BOT_TOKEN=
DATABASE_URL=
ADMIN_ID=
PAYMENT_API_KEY=

Jangan isi nilai production di `.env.example`.

---

# 7. DEVELOPMENT VS PRODUCTION

Development:

PC
Laptop
Komputer teman
Komputer sementara
Warnet

Production:

VPS / Server

Production secret hanya berada di environment production.

AI Agent sebisa mungkin tidak membutuhkan production secret untuk coding.

---

# 8. KOMPUTER BARU

Workflow:

Install Git

↓

Clone repository

↓

Masuk folder project

↓

Baca README.md

↓

Baca AGENTS.md

↓

Baca docs/START_HERE.md

↓

Setup development environment

↓

Baca CURRENT_TASK.md

↓

Buka AI Agent

↓

AI membaca documentation

↓

Coding

↓

Test

↓

Git diff

↓

Commit

↓

Push

---

# 9. WORKFLOW PINDAH AI

Agent A

↓

Selesaikan pekerjaan

↓

Test

↓

Update AI_HANDOFF.md

↓

Update CURRENT_TASK.md

↓

Git commit

↓

Git push

↓

GitHub

↓

Agent B

↓

git pull

↓

Baca documentation

↓

Baca AI_HANDOFF.md

↓

Lanjutkan pekerjaan

---

# 10. WORKFLOW PINDAH KOMPUTER

Komputer lama:

git status

git diff

test

update documentation

git commit

git push

↓

GitHub

↓

Komputer baru:

git clone / git pull

↓

setup environment

↓

baca START_HERE.md

↓

baca CURRENT_TASK.md

↓

buka AI Agent

↓

lanjutkan pekerjaan

---

# 11. KOMPUTER TEMAN / WARNET

Boleh:

- clone repository
- edit source code
- test development
- commit
- push

Jangan:

- menyimpan production secret
- menyimpan password penting
- menyimpan SSH private key
- login browser ke akun penting jika tidak diperlukan
- menyimpan token permanen

Setelah selesai:

- push pekerjaan
- logout account jika diperlukan
- hapus folder project
- hapus credential/session
- jangan tinggalkan `.env`

---

# 12. GIT RULE

Sebelum commit:

git status

git diff

Periksa:

- source code
- `.env`
- secrets
- credential
- file tidak sengaja
- perubahan yang tidak berkaitan

Dilarang menggunakan secara sembarangan:

git reset --hard

git clean -fd

git checkout .

Jangan menghapus pekerjaan sebelumnya tanpa persetujuan.

---

# 13. CODING RULE

AI harus:

- membaca documentation
- memahami architecture
- inspect code
- membuat rencana
- mengubah file seperlunya
- tidak rewrite project tanpa alasan
- tidak menghapus fitur existing
- tidak mengganti framework tanpa alasan
- melakukan testing
- membuat handoff

---

# 14. STANDARD AI REPORT

Setelah bekerja, AI harus melaporkan:

TASK:

CHANGED FILES:

IMPLEMENTED:

TESTED:

TEST RESULT:

KNOWN ISSUES:

NEXT STEP:

GIT STATUS:

---

# 15. PRINSIP UTAMA

AI bisa diganti.

Model bisa diganti.

IDE bisa diganti.

Komputer bisa diganti.

Percakapan bisa hilang.

Tetapi:

GitHub + Documentation + Git History

harus tetap membuat project dapat dilanjutkan.

VIRALINMAS harus AI-agnostic dan computer-agnostic.