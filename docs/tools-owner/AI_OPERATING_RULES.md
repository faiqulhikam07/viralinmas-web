# VIRALINMAS AI Operating Rules

**Status:** CANONICAL — workflow AI aktif dan satu-satunya canonical home untuk
exact provider/model/9Router combo

**Updated:** 2026-09-20
**Applies to:** seluruh repository dan pekerjaan VIRALINMAS

## 1. Authority dan source of truth

Jika informasi konflik, gunakan urutan berikut:

1. Instruksi owner terbaru yang eksplisit.
2. Repo, branch, dan Git state aktual pada repository terkait.
3. Source dan automated tests untuk fakta implementasi.
4. `CURRENT_TASK` repository terkait.
5. Canonical PRD, Checklist, Architecture, dan Decisions.
6. Chat-context.
7. Historical audit, archive, dan report.

Jangan menebak. Gunakan `UNVERIFIED` bila evidence tidak cukup.

## 2. Workflow aktif

```text
OWNER
→ diskusi dengan GPT Chat sebagai Technical Lead
→ GPT Chat menentukan batch/task + acceptance criteria
→ GPT Chat memberi prompt executor siap copy-paste
→ OWNER memilih executor/model sendiri
→ executor inspect / implement / automated test
→ executor report
→ GPT Chat review PASS / FIX / NEXT
→ jika PASS, GPT Chat memberi Git commands exact-path dalam satu blok
→ OWNER menjalankan Git
→ lanjut hanya setelah keputusan owner
```

- Owner adalah final authority.
- Owner melakukan Git mutation, deploy, production, dan destructive action.
- GPT Chat adalah Technical Lead untuk scope, acceptance criteria, review, dan
  keputusan PASS/FIX/NEXT.
- Executor tidak melakukan Git mutation.
- Owner bebas memilih executor/model lain; combo bukan authority untuk
  menentukan task.
- Current portfolio state: **PAUSED / AWAIT OWNER INSTRUCTION**. Jangan membuat
  roadmap atau coding task baru hanya untuk mengisi NEXT.

## 3. 9Router routing canonical

Bagian ini adalah **satu-satunya** tempat exact provider/model combo disimpan.
Dokumen lain hanya boleh menunjuk ke file ini. Jangan menyimpan credential,
provider key, account detail, atau private endpoint di dokumentasi.

### `vir-heavy` — ROUND ROBIN

1. `oc/nemotron-3.5-lightning-free`
2. `oc/mimo-v2.5-free`
3. `gemini/gemini-3.5-flash-lite`
4. `openrouter/nex-agi/nex-n2.5-mini:free`
5. `openrouter/cohere/north-mini-code:free`
6. `openrouter/inclusionai/ling-3.0-flash-fin:free`

### `vir-heavy-max` — ROUND ROBIN

1. `oc/ling-3.0-flash-fin-free`
2. `oc/mimo-v2.5-free`
3. `gemini/gemini-3.5-flash-lite`
4. `openrouter/nex-agi/nex-n2.5-pro:free`
5. `openrouter/dots-studio/dots-3-note-preview:free`
6. `openrouter/inclusionai/ling-3.0-flash-vl:free`

### `vir-daily`

**UNVERIFIED.** Tidak ada exact current combo yang dapat dibuktikan dari
dokumentasi/config non-secret lokal yang diaudit pada 2026-09-20. Jangan
mengarang atau menyalin combo lama. Verifikasi state/config 9Router yang
berwenang sebelum memperbarui bagian ini.

9Router adalah gateway model, bukan agent dan bukan source of truth untuk
product/task decisions. Runtime availability, version, dan health bersifat
dynamic dan harus diverifikasi sebelum dipakai.

## 4. Hard safety rules

1. Executor tidak melakukan Git mutation tanpa instruksi owner untuk exact
   action.
2. Jangan gunakan `git add .`; owner stage path-spesifik.
3. Jangan membaca, menampilkan, atau menyimpan secret, private identifier,
   production data, recovery material, atau provider credential.
4. Jangan menyentuh VPS, production DB, live Telegram/payment, migration,
   restart, atau deploy tanpa exact owner authorization.
5. Jangan menimpa WIP lokal atau memakai destructive Git/filesystem action.
6. Jangan claim test, push, merge, staging, deploy, atau production tanpa
   evidence dari environment yang sesuai.
7. Stop dan eskalasi bila contract, architecture, data safety, atau authority
   ambigu.

## 5. Testing policy

Owner bukan tester manual utama. Gunakan automated test, mock/fake/dummy,
fixture, isolated environment, disposable database, lint/build, dan browser
automation sejauh aman dan relevan.

Telegram live bukan gate rutin. Gunakan mock/fake/offline/staging. Production
tetap tidak boleh disentuh tanpa izin owner.

Jika manual test benar-benar tidak dapat diotomasi, report:

```text
BUTUH TEST OWNER: YA
ALASAN: ...
```

Selain itu: `BUTUH TEST OWNER: TIDAK`.

## 6. Batch dan cross-repo

- Default batch adalah satu coherent feature slice.
- Jangan broaden scope atau memilih batch baru tanpa keputusan owner.
- Default buka satu repo; cross-repo hanya jika contract membutuhkan dan scope
  READ/WRITE/DO NOT EDIT dinyatakan jelas.
- Shared database/payment changes harus memeriksa contract Web dan Payment.

## 7. Evidence dan reporting

Bedakan level: CODED → AUTOMATED TESTED → LOCAL PASS → STAGING PASS →
PRODUCTION VERIFIED. Jangan melompati level tanpa evidence.

Format report default executor:

```text
DONE
- ...

PROSES
- ...

BELUM
- ...

FILES CHANGED
- ...

VALIDATION
- ...

BUTUH TEST OWNER
- TIDAK

GIT MUTATION
- NONE

STOP — NO GIT MUTATION
```

## 8. Documentation ownership

- Active/current checkpoint per repo: `docs/CURRENT_TASK.md`.
- Portfolio status: Master Checklist.
- Product contract: Master PRD.
- Durable architecture: Architecture.
- Locked decisions: Decisions.
- Stable/merged milestone: root CHANGELOG.
- Owner tutorial/commands: `docs/tools-owner/START_HERE.md`.
- GPT Chat continuity: `VIRALINMAS_GPT_CHAT_RULES.md` plus
  `docs/chat-context/`.
- Historical audits/reports/archive are evidence only, never current status.

Hard safety or authority rules berubah hanya melalui keputusan owner yang
eksplisit.
