# PAYMENT Chat Context

Updated: 2026-09-17

## PURPOSE

Canonical Payment/VIP Telegram Bot runtime: business logic pembayaran/membership Telegram.

## WORK LOCATION

`C:\dev-vir\payment-bot`

## SOURCE OF TRUTH

1. Repo Payment aktual (`C:\dev-vir\payment-bot`) + Git/branch/task di repo itu.
2. Shared PostgreSQL contract dengan Web bila ada perubahan relevan.
3. File ini hanya fakta stabil; status dinamis wajib refresh dari repo Payment.

## DONE

- Source bot Payment sudah menjadi baseline migrasi Web.

## PROSES

- UNVERIFIED — REFRESH FROM PAYMENT REPO.

## BELUM

- UNVERIFIED — REFRESH FROM PAYMENT REPO.

## LAST CHECKPOINT

- UNVERIFIED — REFRESH FROM PAYMENT REPO.

## NEXT

- Saat chat Payment digunakan: refresh branch/task/tests/current commit dari repo Payment, lalu tentukan NEXT.

## IMPORTANT BOUNDARIES

- Payment Bot adalah runtime terpisah dari Web.
- Shared contract Web/PostgreSQL perlu compatibility check bila ada perubahan relevan.
- Jangan menebak current commit/branch/payment status teknis yang belum dibuktikan.
- Production/payment live action hanya dengan explicit owner approval.
