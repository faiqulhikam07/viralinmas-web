# Authentication Roadmap

## Development

- Login sementara: username + password.
- Gunakan `DEV_OWNER_USERNAME` dan `DEV_OWNER_PASSWORD` hanya pada environment development/test.
- `seed_dev_owner.py` menolak berjalan pada `APP_ENV=production`.
- Jangan commit `.env` atau password aktual.

## Production target

- OWNER login dengan email + password dan email terverifikasi.
- ADMIN ditambahkan sebagai pending invitation.
- Aktivasi ADMIN memerlukan approval/verifikasi OWNER melalui email.
- Token invitation, verification, reset-password, dan approval harus random, hashed di database, single-use, dan memiliki expiry.
- Session existing dapat dipertahankan; identifier login berpindah dari username ke email melalui migration terencana.

Schema/email workflow production belum diaktifkan selama fase development agar tidak menambah scope sebelum Payment Bot management parity selesai.
