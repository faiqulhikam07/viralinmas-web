# VIRALINMAS — Terminal Command Standard

Patokan owner untuk command yang dikirim ChatGPT/agent saat bekerja di Windows lokal atau VPS.

Dokumen ini berlaku lintas repo VIRALINMAS. Jangan duplikasi aturan yang sama ke setiap repo kecuali ada kebutuhan repo-spesifik.

## 1. Selalu sebut target terminal

Sebelum command, jelaskan command harus dijalankan di mana:

```text
LOCAL WORK
→ Windows PowerShell lokal / VS Code terminal lokal

SSH MASTER
→ shell Linux di VPS
```

Jangan mencampur syntax PowerShell dan Bash dalam satu blok tanpa penjelasan eksplisit.

## 2. Multi-line Linux / SSH wajib satu-paste satu-eksekusi

Untuk command Linux/VPS yang terdiri dari beberapa baris dan dimaksudkan dijalankan sebagai satu batch, gunakan heredoc agar terminal menunggu blok lengkap sebelum eksekusi.

Format default:

```bash
bash <<'VIRALINMAS_BLOCK'
set -e

echo "contoh"
# command lain
VIRALINMAS_BLOCK
```

Tujuan:

- right-click paste tidak menjalankan potongan command secara acak;
- output lebih mudah dibaca;
- owner cukup paste sekali;
- checkpoint audit lebih jelas.

Gunakan nama marker yang deskriptif jika membantu, misalnya:

```bash
bash <<'VPS_AUDIT'
# read-only audit
VPS_AUDIT
```

atau:

```bash
bash <<'PAYMENT_STAGING_CHECK'
# staging check
PAYMENT_STAGING_CHECK
```

## 3. Multi-line PowerShell yang harus menunggu blok lengkap

Untuk command Windows PowerShell beberapa baris yang harus dipaste sebagai satu unit, gunakan script block:

```powershell
& {
    Write-Host "contoh"
    # command lain
}
```

PowerShell akan menunggu penutup `}` sebelum menjalankan blok.

Untuk satu atau dua command sederhana yang aman, blok wrapper tidak wajib.

## 4. Jangan bungkus command interaktif sembarangan

Command yang membutuhkan interaksi langsung seperti:

```text
ssh login yang meminta password
prompt yes/no
sudo/password prompt
editor interaktif
```

boleh dikirim sebagai command terpisah jika wrapper akan membuat flow membingungkan.

Jangan pernah menaruh password/token/private key/secret di command block.

## 5. VPS production: batch kecil + checkpoint

Walaupun memakai one-paste block, perubahan berisiko tidak boleh digabung menjadi batch besar.

Urutan default:

```text
read-only inspect
→ kirim output
→ review
→ mutation kecil yang owner izinkan
→ verify
→ lanjut jika aman
```

Jangan memakai wrapper sebagai alasan untuk menjalankan banyak mutation production sekaligus.

Tetap dilarang tanpa izin owner eksplisit:

```text
restart/stop production service
deploy production
production migration
DB/data mutation
nginx/DNS/9Router production mutation
git reset/clean/force operation
```

## 6. Repo identity wajib jelas

Jika command atau prompt berhubungan dengan repo, selalu tulis repo exact.

Contoh:

```text
REPO: PAYMENT
GitHub: faiqulhikam07/payment-bot
Local: C:\dev-vir\payment-bot
```

Untuk VPS, tulis environment/path jika relevan:

```text
ENV: STAGING
PATH: /opt/payment-bot-staging
```

atau:

```text
ENV: PRODUCTION
PATH: /root/viralinmas/payment-bot
```

Production path bukan izin untuk melakukan mutation.

## 7. Prinsip utama

```text
Command pendek + sederhana
→ command biasa boleh

Command multi-line Linux/VPS
→ default heredoc one-paste

Command multi-line PowerShell
→ default & { ... }

Command berisiko
→ kecil, terpisah, checkpoint, verifikasi
```

Owner adalah final authority. Jika target terminal, repo, environment, atau dampak command ambigu, jangan menebak.