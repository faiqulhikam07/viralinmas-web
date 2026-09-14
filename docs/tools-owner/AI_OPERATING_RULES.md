# VIRALINMAS AI Operating Rules

**Status:** Canonical
**Updated:** 2026-09-15
**Applies to:** seluruh repository dan pekerjaan VIRALINMAS

## 1. Authority

- Owner adalah final authority untuk product decision, Git mutation, deploy,
  production, secret, dan destructive action.
- GPT Chat adalah technical lead untuk planning, review, troubleshooting,
  prompt, keputusan, dan checkpoint.
- Repository, source, tests, Git history, dan canonical docs adalah continuity
  layer. Percakapan AI bukan source of truth permanen.

## 2. Hard safety rules

1. AI tidak melakukan Git mutation tanpa instruksi owner untuk exact action.
2. Jangan gunakan `git add .`; owner stage path-spesifik.
3. Jangan menampilkan atau menyimpan secret, private identifier, production
   data, recovery material, atau provider credential.
4. Jangan menyentuh VPS, production DB, live Telegram/payment, migration, atau
   deploy tanpa exact authorization.
5. Satu writer per file/domain.
6. Jangan menimpa WIP lokal atau menggunakan destructive Git/filesystem action.
7. Jangan claim test, push, merge, staging, deploy, atau production tanpa
   evidence dari environment yang sesuai.
8. Stop dan eskalasi bila contract, architecture, data safety, atau authority
   ambigu.

## 3. Role definitions

### GPT Chat — Technical Lead

Digunakan untuk:

- planning dan scope;
- acceptance criteria;
- memilih executor/risk level;
- review diff/test/report;
- troubleshooting;
- membuat prompt bounded;
- keputusan PASS/FIX/NEXT;
- checkpoint dan owner Git command.

GPT Chat tidak boleh menganggap tindakan lokal/remote terjadi tanpa evidence.

### GPT Work lokal — Local workspace executor

Digunakan untuk:

- workspace inspection;
- audit lintas file/repo;
- substantial multi-file local work bila diminta;
- targeted implementation/test;
- diff/status verification;
- menghasilkan handoff reviewable.

GPT Work lokal tidak melakukan Git mutation, deploy, production access, atau
secret read tanpa exact owner authorization.

### VIR Daily — Light/routine executor

Digunakan untuk:

- docs;
- small fixes;
- mechanical implementation;
- UI/CSS ringan;
- simple CRUD/wiring;
- focused unit tests;
- low-risk refactor kecil.

### VIR Heavy — Normal multi-file executor

Digunakan untuk:

- coherent backend/frontend feature slice;
- normal multi-file implementation;
- service/API integration;
- regression work dengan risiko sedang;
- pekerjaan yang terlalu besar untuk VIR Daily tetapi bukan critical.

### VIR Heavy Max — Critical/high-risk executor

Digunakan untuk:

- payment correctness;
- database migration/cutover;
- concurrency/race condition;
- idempotency/double execution;
- authentication/authorization/security;
- recovery dan ambiguous delivery;
- production-sensitive behavior;
- destructive/irreversible flow design.

Heavy Max tidak memperluas authority. Ia tetap tidak boleh melakukan Git atau
production action tanpa owner.

### Senior final review

Wajib sebelum critical checkpoint menuju production apabila risikonya tinggi.
Reviewer harus memeriksa business contract, failure modes, idempotency,
concurrency, migration/rollback, security, dan test quality.

Nama provider/model reviewer dapat berubah. Safety policy tidak boleh bergantung
pada satu provider atau model ID.

## 4. 9Router

9Router adalah **model gateway**:

- bukan source of truth;
- bukan coding agent;
- tidak memberi authority tambahan;
- sekarang berada pada VPS menurut owner context;
- bind internal `127.0.0.1:20128`;
- client menggunakan SSH tunnel atau approved private path.

Current combo names:

- `vir-daily`;
- `vir-heavy`;
- `vir-heavy-max`.

Provider/model composition bersifat adaptive dan tidak ditulis sebagai hard
safety rule. Jangan simpan provider credential di repo, chat, docs, atau public
PC. Restricted tunnel user masih PLANNED/UNVERIFIED.

## 5. Risk routing

| Task | Default route |
|---|---|
| Docs, typo, mechanical edit | VIR Daily |
| Small fix/simple CRUD/UI | VIR Daily |
| Normal multi-file feature | VIR Heavy |
| Cross-repo/local audit | GPT Work lokal atau VIR Heavy, sesuai scope |
| Payment/migration/concurrency/security | VIR Heavy Max |
| Ambiguous architecture/authority | GPT Chat + owner |
| Critical production checkpoint | Senior final review + owner approval |
| Git/deploy/production execution | Owner |

## 6. Standard workflow

```text
GPT Chat scope
-> choose Daily / Heavy / Heavy Max / GPT Work lokal
-> inspect + implement
-> targeted tests
-> executor report
-> GPT Chat review
-> senior final review when critical
-> owner Git checkpoint
-> production only with separate approval
```

## 7. Evidence and reporting

Setiap executor mengakhiri task dengan:

```text
FILES CHANGED
SOURCE/TEST IMPACT
TEST RESULT
DIFF CHECK
GIT STATUS
KNOWN RISKS
SUDAH / PROSES / BELUM
STOP — NO GIT MUTATION
```

Bedakan:

- CODED;
- AUTOMATED TESTED;
- LOCAL PASS;
- STAGING PASS;
- PRODUCTION VERIFIED.

## 8. Cross-repo work

Default buka satu repo. Root `C:\dev-vir` hanya digunakan bila task dinyatakan
lintas repo dan prompt menyebut READ, WRITE, serta DO NOT EDIT boundaries.

Shared database/payment changes harus memeriksa contract Web dan Payment.

## 9. Telegram identity policy

- Bot platform owner, application owner/admin, dan channel/group owner berbeda.
- Application role menggunakan IDs dari environment/config.
- Repo tidak menyimpan private handle, numeric user/chat ID, token, invite link,
  atau account recovery data.
- Jangan membuat replacement bot, mengganti username, atau revoke token hanya
  karena account operator sementara tidak dapat diakses.

## 10. Change policy

Hard safety rules berubah hanya melalui keputusan owner yang eksplisit. Model,
provider, combo composition, quota, dan tool availability boleh berubah tanpa
mengubah authority atau production safety.
