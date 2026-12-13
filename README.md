# SIMBA-GURAME (Sistem Informasi Manajemen Budi Daya Ikan Gurame)

Aplikasi web manajemen budi daya pembesaran ikan gurame berbasis **FastAPI**, **Jinja2**, dan **MySQL 8.0** (Modul 7 - Modul 10 Praktikum Sistem Informasi).

## Menjalankan Aplikasi Secara Lokal

```bash
uv run run.py
```

Menjalankan pengujian otomatis (`pytest`):

```bash
uv run pytest -v
```

Server berjalan secara default pada alamat dan port yang diatur di berkas `.env` (`http://127.0.0.1:18007`).

## Akun Uji Default

- **Pemilik / Admin (`A-02`)**: `slamet.pemilik@simbagurame.local` / `admin2026`
- **Operator Kolam (`A-01`)**: `fadli.operator@simbagurame.local` / `gurame2026`
