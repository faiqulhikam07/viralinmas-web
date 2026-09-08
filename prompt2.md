Saya sedang membuka VIRALINMAS dari komputer baru.

Anggap ini sebagai WORKSPACE sementara.

Jangan langsung coding.

## STEP 1 — CHECK ENVIRONMENT

Periksa apakah tersedia:

```bash
git --version
python --version
node --version
npm --version
```

Jika command tidak tersedia, beri tahu saya.

Jangan menginstal software secara otomatis tanpa izin.

## STEP 2 — CHECK PROJECT

Periksa:

```bash
git status
git branch --show-current
git log --oneline -10
```

## STEP 3 — READ DOCUMENTATION

Baca:

```text
README.md
AGENTS.md
docs/START_HERE.md
docs/PROJECT_CONTEXT.md
docs/ARCHITECTURE.md
docs/DATABASE.md
docs/SECURITY.md
docs/CURRENT_TASK.md
docs/AI_HANDOFF.md
docs/DECISIONS.md
```

Jangan mengubah file terlebih dahulu.

## STEP 4 — UNDERSTAND CURRENT STATE

Berikan ringkasan:

1. Project ini apa
2. Technology stack
3. Architecture
4. Current task
5. Last completed work
6. Unfinished work
7. Known issues
8. Next step

## STEP 5 — SECURITY

Jangan meminta saya mengirim:

* password
* bot token
* API key
* database password
* SSH private key
* payment secret
* production credential

Jika membutuhkan environment variable, cukup sebutkan nama variable.

Contoh:

```text
BOT_TOKEN
DATABASE_URL
PAYMENT_API_KEY
```

Jangan meminta nilai sebenarnya.

## STEP 6 — WAIT

Setelah onboarding selesai, jangan mengubah source code.

Tunggu instruksi saya.

Tujuan tahap ini hanya memastikan kamu memahami kondisi project.
