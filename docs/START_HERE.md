# WEB — START HERE

Repo: `faiqulhikam07/viralinmas-web`

## Baca ini dulu

- Task/status OWNER → `CURRENT_TASK.md`
- Owner project map/tutorial → `tools-owner/START_HERE.md`
- Product/checklist/architecture/decisions → ikuti canonical docs yang dirujuk dari owner map dan repo source.

## Workflow task

1. OWNER memasukkan task singkat di Notion `Tugas`.
2. GPT Chat cek latest `main` + `CURRENT_TASK.md`, diskusi bila scope ambigu, rapikan judul/scope/acceptance, lalu sync Notion ↔ GitHub.
3. GPT Chat / Work / Kilo mengerjakan task dari GitHub. Kilo hanya local + GitHub.
4. Implement + required automated test + merge/push `main` selesai → `DONE`.
5. Temuan test OWNER yang masih satu scope membuka Task ID yang sama; requirement baru memakai task baru.

Status hanya `BELUM / PARKIR / DONE`. “Selesaikan yang belum” = kerjakan semua `BELUM` WEB satu per satu. Task ID WEB memakai `VIR-WEB-###` dan tidak masuk judul.

Git workflow solo-owner **tanpa PR** kecuali OWNER meminta/GitHub memaksa. Branch opsional.

## VPS

Default runtime target is **STAGING**. Production is touched only when OWNER explicitly says production. Use WEB's isolated staging runtime/data and only OWNER-provided staging resources; never substitute production or sibling-repo resources.

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Production tetap perlu izin eksplisit.

Jika Notion ↔ GitHub konflik: **TASK CONFLICT — OWNER DECISION REQUIRED**.
