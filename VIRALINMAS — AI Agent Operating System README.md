# VIRALINMAS
## AI Agent Operating System

VIRALINMAS menggunakan workflow multi-AI-agent.

Tujuan utama:

> Project dapat dilanjutkan oleh AI Agent mana pun, dari komputer mana pun, tanpa kehilangan konteks dan tanpa membocorkan secret.

---

# 1. Source of Truth

Source of Truth project:

```text
GitHub Repository
```

Bukan:

- ChatGPT conversation
- Claude conversation
- Antigravity conversation
- Cursor conversation
- Gemini conversation

AI conversation hanya temporary workspace.

Dokumentasi project disimpan di repository.

---

# 2. AI Agents

## Primary

### Google Antigravity

Role:

- primary coding agent
- feature development
- debugging
- browser testing
- multi-file implementation
- autonomous tasks

---

## Secondary

### OpenAI Codex

Role:

- code review
- debugging
- refactoring
- security review
- alternative implementation

---

### Claude Code

Role:

- architecture review
- complex reasoning
- refactoring review
- security analysis

---

### Gemini CLI

Role:

- terminal coding
- project inspection
- debugging
- second opinion
- temporary computer workflow

---

### Cursor

Role:

- alternative AI IDE
- daily development
- Agent Mode
- Plan Mode
- Debug Mode
- code review

---

# 3. Universal Agent Rules

Every AI Agent must read:

```text
README.md
AGENTS.md
docs/PROJECT_CONTEXT.md
docs/ARCHITECTURE.md
docs/SECURITY.md
docs/CURRENT_TASK.md
docs/AI_HANDOFF.md
docs/DECISIONS.md
```

before making major changes.

---

# 4. Project Documentation

```text
docs/
├── PROJECT_CONTEXT.md
├── ARCHITECTURE.md
├── DATABASE.md
├── SECURITY.md
├── DEPLOYMENT.md
├── CURRENT_TASK.md
├── AI_HANDOFF.md
├── CHANGELOG_AI.md
└── DECISIONS.md
```

## PROJECT_CONTEXT.md

Menjelaskan:

- tujuan project
- fitur utama
- user
- business logic
- technology stack

## ARCHITECTURE.md

Menjelaskan:

- frontend
- backend
- database
- API
- service
- deployment architecture

## DATABASE.md

Menjelaskan:

- tabel
- relasi
- field penting
- migration
- database rules

## SECURITY.md

Menjelaskan:

- authentication
- authorization
- secret management
- environment variables
- deployment security
- prohibited actions

## DEPLOYMENT.md

Menjelaskan:

- development
- staging
- production
- VPS
- deployment procedure
- rollback

## CURRENT_TASK.md

Selalu menunjukkan:

```text
TASK AKTIF
STATUS
PEKERJAAN TERAKHIR
PEKERJAAN BELUM SELESAI
NEXT STEP
BLOCKER
```

## AI_HANDOFF.md

Catatan khusus untuk AI Agent berikutnya.

## CHANGELOG_AI.md

Riwayat pekerjaan AI.

## DECISIONS.md

Keputusan architecture penting.

---

# 5. Git Workflow

Default:

```text
work
 ↓
test
 ↓
git diff
 ↓
commit
 ↓
push
```

Jangan menggunakan destructive command tanpa izin.

Dilarang secara default:

```bash
git reset --hard
git clean -fd
git checkout .
```

---

# 6. Secrets

Dilarang commit:

```text
.env
password
API key
bot token
database password
private key
SSH key
payment secret
session token
```

Gunakan:

```text
.env.example
```

sebagai template.

---

# 7. Development Environment

Development boleh dilakukan pada:

- PC pribadi
- laptop
- komputer teman
- komputer sementara
- cloud development environment

Production secret tidak boleh disimpan pada komputer sementara.

---

# 8. Portable Workflow

Komputer baru:

```bash
git clone <REPOSITORY>
cd <PROJECT>
```

Kemudian:

1. install dependencies
2. copy `.env.example` menjadi `.env`
3. isi development credentials jika diperlukan
4. jalankan project
5. baca dokumentasi
6. lanjutkan task

Setelah selesai:

```bash
git status
git diff
git add .
git commit -m "..."
git push
```

Komputer sementara:

```text
commit
push
logout
hapus folder project
hapus credential/session
```

---

# 9. AI Handoff

Jika pindah AI Agent:

```text
Agent A
 ↓
commit/push
 ↓
GitHub
 ↓
Agent B
 ↓
read docs
 ↓
inspect git
 ↓
continue
```

Agent B tidak boleh menganggap percakapan Agent A sebagai source of truth.

---

# 10. Standard Agent Report

Setiap AI Agent selesai bekerja harus memberikan:

```text
TASK:
...

CHANGED FILES:
...

IMPLEMENTED:
...

TESTED:
...

TEST RESULT:
...

KNOWN ISSUES:
...

NEXT STEP:
...

GIT STATUS:
...
```

---

# 11. Rule Utama

## AI dapat diganti.

## Komputer dapat diganti.

## Model dapat diganti.

## IDE dapat diganti.

## Project context tidak boleh hilang.

GitHub + dokumentasi project adalah memori jangka panjang VIRALINMAS.