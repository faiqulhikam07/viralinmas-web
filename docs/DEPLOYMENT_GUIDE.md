# Panduan Deployment Production — VIRALINMAS Web

Dokumen ini berisi panduan praktis langkah demi langkah untuk melakukan deploy dan aktivasi web management dashboard pada domain **`https://viralinmas.biz.id`** setelah Anda melakukan upgrade RAM ke **4GB** di Domainesia.

---

## 📋 Informasi Lingkungan Production

* **VPS Host:** `media-2`
* **IP Server:** `103.169.206.126`
* **OS:** Ubuntu 24.04.4 LTS
* **Domain:** `viralinmas.biz.id` dan `www.viralinmas.biz.id`
* **Direktori Utama:** `/root/viralinmas/`
* **Database:** PostgreSQL (`viralinmas_prod`, user `viralinmas_app`, `localhost:5432`)
* **Proses PM2:**
  1. `payment-bot` (Telegram bot – saat ini aktif)
  2. `viralinmas-api` (Backend FastAPI – port 8000)
  3. `viralinmas-web` (Frontend Next.js – port 3000)

---

## 🛠️ Langkah-Langkah Eksekusi di VPS

### Langkah 1: Arahkan DNS Domain di Domainesia
Sebelum mengaktifkan SSL HTTPS, pastikan domain sudah mengarah ke IP VPS Anda:
1. Buka Client Area / DNS Management Domainesia.
2. Tambahkan / periksa DNS Record untuk domain `viralinmas.biz.id`:
   * **Tipe:** `A` | **Name:** `@` (atau kosong) | **RDATA / IP:** `103.169.206.126`
   * **Tipe:** `A` (atau `CNAME`) | **Name:** `www` | **RDATA / IP:** `103.169.206.126`
3. Tunggu hingga propagasi DNS terbaca (dapat dicek via terminal VPS):
   ```bash
   ping viralinmas.biz.id
   ```

---

### Langkah 2: Upgrade Paket VPS ke 4GB RAM
1. Lakukan upgrade paket melalui dashboard Domainesia (Cloud VPS / VPS KVM ke kapasitas minimal 4GB RAM).
2. Setelah upgrade selesai dan server aktif kembali, login SSH ke VPS:
   ```bash
   ssh root@103.169.206.126
   ```
3. Verifikasi ketersediaan RAM:
   ```bash
   free -h
   ```
   *Pastikan Total RAM terbaca ~3.8G – 4.0G.*

---

### Langkah 3: Update Konfigurasi Environment (`web.env`)
Periksa file environment production di folder shared:
```bash
nano /root/viralinmas/shared/web.env
```
Pastikan variabel berikut sudah terisi dengan benar:
* `APP_ENV="production"`
* `FRONTEND_ORIGIN="https://viralinmas.biz.id"`
* `DATABASE_URL` mengarah ke database production PostgreSQL.
* `TELEGRAM_PAYMENT_BOT_TOKEN` berisi token bot Telegram resmi.

> **Penting:** Jangan pernah membagikan atau meng-commit file secret ini ke Git.

---

### Langkah 4: Setup Nginx Reverse Proxy & SSL (HTTPS)
Jalankan script setup Nginx yang sudah disediakan:
```bash
bash /root/viralinmas/viralinmas-web/deploy/scripts/setup-vps-services.sh
```

Setelah Nginx aktif, pasang sertifikat SSL gratis via Let's Encrypt / Certbot:
```bash
certbot --nginx -d viralinmas.biz.id -d www.viralinmas.biz.id
```
*(Ikuti instruksi interaktif di layar, masukkan email admin dan pilih redirect HTTP ke HTTPS).*

---

### Langkah 5: Jalankan Script Deploy Otomatis
Jalankan script deploy production sekali jalan:
```bash
bash /root/viralinmas/viralinmas-web/deploy/scripts/deploy-production.sh
```

Script ini otomatis melakukan:
1. `git pull origin main` untuk mengambil source code terbaru.
2. Update dependensi Python & migrasi database PostgreSQL via Alembic.
3. Build Next.js produksi (`npm run build`).
4. Memulai/me-reload service `viralinmas-api` dan `viralinmas-web` di PM2.
5. Verifikasi respon health check backend.

---

### Langkah 6: Simpan Status PM2
Pastikan PM2 otomatis menyala jika VPS suatu saat di-restart:
```bash
pm2 save
pm2 startup
```

---

## 🔍 Verifikasi & Uji Coba

1. **Cek Status Service:**
   ```bash
   pm2 status
   ```
   *Ketiga service (`payment-bot`, `viralinmas-api`, `viralinmas-web`) harus berstatus `online`.*

2. **Cek Health API:**
   Buka di browser:
   👉 `https://viralinmas.biz.id/api/v1/health`
   *Response yang diharapkan: `{"success":true,"data":{"status":"ok","database":{"status":"ok"}}}`*

3. **Buka Web Dashboard:**
   Buka di browser:
   👉 `https://viralinmas.biz.id`
   *Halaman login admin VIRALINMAS akan terbuka melalui koneksi aman HTTPS.*

---

## 🚑 Troubleshooting & Monitoring

* **Melihat log real-time API Backend:**
  ```bash
  pm2 logs viralinmas-api
  ```
* **Melihat log real-time Web Frontend:**
  ```bash
  pm2 logs viralinmas-web
  ```
* **Melihat log Nginx jika terjadi error 502 Bad Gateway:**
  ```bash
  tail -n 50 /var/log/nginx/error.log
  ```
* **Restart seluruh service:**
  ```bash
  pm2 restart all
  ```
