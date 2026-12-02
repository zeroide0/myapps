# SIMBA-GURAME (Sistem Informasi Manajemen Budi Daya Ikan Gurame)

Aplikasi web manajemen budi daya pembesaran ikan gurame berbasis **FastAPI**, **Jinja2**, dan **MySQL 8.0** (Modul 7 - Modul 10 Praktikum Sistem Informasi).

## Menjalankan Aplikasi Secara Lokal

```bash
uv run --with fastapi --with uvicorn --with jinja2 --with pymysql --with cryptography --with python-multipart --with bcrypt python run.py
```

Atau jalankan server langsung pada port 8000 / 18007 menggunakan konfigurasi `.env`.

## Akun Uji Default

- **Pemilik / Admin (`A-02`)**: `slamet.pemilik@simbagurame.local` / `admin2026`
- **Operator Kolam (`A-01`)**: `fadli.operator@simbagurame.local` / `gurame2026`
