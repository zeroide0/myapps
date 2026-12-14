# SIMBA-GURAME

Sistem Informasi Manajemen Budi Daya Ikan Gurame berbasis FastAPI, Jinja2, PyMySQL, dan MySQL 8.0.

## Arsitektur Layanan

Aplikasi terdiri atas tiga layanan yang didefinisikan dalam `docker-compose.yml`:

| Layanan | Image / Build | Port Default (Bind `0.0.0.0`) | Fungsi |
| :--- | :--- | :--- | :--- |
| `app` | `Dockerfile` (Python 3.11 + `uv`) | `0.0.0.0:18007 -> 18007` | Server web FastAPI + Jinja2 SSR |
| `db` | `mysql:8.0` | `0.0.0.0:3307 -> 3306` | Basis data relasional InnoDB (12 tabel) |
| `adminer` | `adminer:latest` | `0.0.0.0:8080 -> 8080` | Antarmuka web administrasi basis data MySQL |

Port host MySQL Docker diset default ke `3307` agar tidak bentrok dengan layanan MySQL lokal yang biasanya memakai port `3306`.

## Prasyarat

- **Mode Full Docker (`docker compose`):** Docker Engine dan Docker Compose v2.
- **Mode Host + Auto-Setup Docker (`uv run run.py`):** Docker Engine, Docker Compose v2, dan `uv` (Python >= 3.11 dikelola oleh `uv`).

## Struktur Direktori

```text
simba_gurame/
├── Dockerfile                # Image produksi FastAPI berbasis uv
├── .dockerignore             # Pengecualian berkas build Docker
├── docker-compose.yml        # Definisi layanan db (MySQL 8.0), adminer, dan app
├── pyproject.toml            # Deklarasi dependensi proyek uv
├── uv.lock                   # Lockfile versi dependensi
├── .env.example              # Template variabel lingkungan
├── .env                      # Konfigurasi lokal (tidak masuk Git)
├── run.py                    # Entrypoint aplikasi dengan auto-setup Docker & schema
├── app/
│   ├── config.py             # Pemuat variabel dari .env dan environment sistem
│   ├── auth.py               # Verifikasi bcrypt dan cookie sesi bertanda tangan HMAC-SHA256
│   ├── main.py               # Registrasi FastAPI router, static files, dan handler 403/login
│   ├── database/
│   │   ├── connection.py     # Helper koneksi dan transaksi PyMySQL berparameter
│   │   ├── init_db.py        # Otomasi startup Docker, wait MySQL, dan import schema
│   │   └── schema_mysql.sql  # DDL 12 tabel InnoDB + seed data awal
│   ├── services/
│   │   └── aquaculture.py    # Rumus domain BR-01 s.d. BR-07 dan agregasi siklus aktif
│   ├── routers/              # auth, dashboard, kolam, siklus, pakan, monitoring, tengkulak, panen, pengguna, laporan
│   ├── templates/            # Template HTML Jinja2 responsif (Desktop, Tablet, Seluler)
│   └── static/               # CSS dan JS luring tanpa CDN eksternal
└── tests/
    └── test_simba_gurame.py  # 22 skenario pengujian otomatis pytest (TS-01 s.d. TS-08)
```

## Konfigurasi Variabel Lingkungan (`.env`)

Seluruh konfigurasi dibaca melalui berkas `.env` dan environment sistem (`OS env > .env > fallback default`). Tidak ada kredensial basis data yang ditulis permanen di dalam kode sumber.

Salin template terlebih dahulu jika berkas `.env` belum tersedia (atau biarkan `uv run run.py` menyalinnya otomatis):

```bash
cp .env.example .env
```

Daftar variabel dalam `.env`:

| Variabel | Default (`.env.example`) | Keterangan |
| :--- | :--- | :--- |
| `APP_NAME` | `SIMBA-GURAME` | Nama aplikasi pada judul FastAPI dan log startup |
| `APP_ENV` | `development` | Lingkungan eksekusi aplikasi |
| `APP_HOST` | `0.0.0.0` | Alamat bind server Uvicorn (dapat diakses dari jaringan lokal) |
| `APP_PORT` | `18007` | Port HTTP aplikasi web |
| `SECRET_KEY` | `ganti-dengan-kunci-rahasia-panjang-di-produksi` | Kunci penandatanganan HMAC-SHA256 cookie sesi |
| `DB_HOST` | `127.0.0.1` | Host tujuan koneksi MySQL dari host lokal (di dalam container `app` otomatis di-override menjadi `db`) |
| `DB_PORT` | `3307` | Port MySQL Docker yang dipublikasikan ke host (di dalam container `app` otomatis `3306`) |
| `DB_NAME` | `simba_gurame` | Nama skema basis data MySQL |
| `DB_USER` | `root` | Pengguna basis data |
| `DB_PASSWORD` | `simba_dev_password` | Kata sandi root MySQL (dipakai bersama oleh container `db` dan klien `app`) |
| `DB_CHARSET` | `utf8mb4` | Karakter set koneksi MySQL |
| `ADMINER_PORT` | `8080` | Port HTTP antarmuka Adminer |
| `AUTO_DOCKER` | `true` | Jika `true`, `uv run run.py` otomatis menjalankan `docker compose up -d db adminer` |

## Cara Menjalankan Aplikasi

### Mode 1: Host dengan Auto-Setup Docker (`uv run run.py`)

Cocok untuk pengembangan lokal maupun demonstrasi cepat dari terminal.

```bash
uv run run.py
```

Urutan yang dijalankan otomatis oleh `run.py`:
1. Menyalin `.env.example` ke `.env` apabila berkas `.env` belum ada.
2. Menjalankan `docker compose up -d db adminer` (jika `AUTO_DOCKER=true` dan tidak berjalan di dalam container).
3. Menunggu server MySQL di `${DB_HOST}:${DB_PORT}` siap menerima koneksi (batas tunggu 60 detik).
4. Memeriksa jumlah tabel pada `${DB_NAME}`; jika kurang dari 12 tabel, mengimpor `app/database/schema_mysql.sql` secara otomatis.
5. Menjalankan server FastAPI/Uvicorn pada `http://0.0.0.0:18007`.

Catatan: jika ingin memakai server MySQL yang sudah terpasang langsung di host tanpa Docker, ubah `AUTO_DOCKER=false`, `DB_PORT=3306`, dan sesuaikan `DB_PASSWORD` pada berkas `.env`.

### Mode 2: Full Docker (`docker compose`)

Menjalankan seluruh layanan (`db`, `adminer`, dan `app`) sepenuhnya di dalam container Docker tanpa perlu memasang Python atau `uv` pada mesin target:

```bash
cp .env.example .env
docker compose up -d --build
```

Memantau log seluruh container:

```bash
docker compose logs -f
```

Menghentikan seluruh container (data MySQL tetap tersimpan di volume `simba_mysql_data`):

```bash
docker compose down
```

## Akses Layanan

Karena seluruh port di-bind ke `0.0.0.0`, layanan dapat diakses dari mesin lokal maupun dari perangkat lain di jaringan lokal yang sama (ganti `<IP_HOST>` dengan alamat IP LAN mesin server):

- Aplikasi Web SIMBA-GURAME: `http://localhost:18007/login` atau `http://<IP_HOST>:18007/login`
- Adminer (Web GUI MySQL): `http://localhost:8080` atau `http://<IP_HOST>:8080`
  - System: `MySQL`
  - Server: `db`
  - Username: nilai `DB_USER` pada `.env` (default `root`)
  - Password: nilai `DB_PASSWORD` pada `.env`
  - Database: nilai `DB_NAME` pada `.env` (default `simba_gurame`)

## Akun Uji Default

Kata sandi disimpan dalam bentuk hash bcrypt pada tabel `pengguna`:

| Peran | Email | Kata Sandi | Ruang Lingkup Akses |
| :--- | :--- | :--- | :--- |
| Pemilik / Admin (`A-02`) | `slamet.pemilik@simbagurame.local` | `admin2026` | Seluruh menu termasuk Panen, Tengkulak, Laporan FCR, dan Pengguna |
| Operator Kolam (`A-01`) | `fadli.operator@simbagurame.local` | `gurame2026` | Dashboard, Kolam, Siklus, Log Pakan, dan Monitoring (rute Admin diblokir HTTP 403) |

## Pengujian Otomatis (`pytest`)

Pastikan layanan `db` sudah berjalan (`docker compose up -d db`), lalu jalankan seluruh 22 test case:

```bash
uv run pytest -v
```

Fixture sesi pada `tests/test_simba_gurame.py` otomatis mereset basis data ke kondisi seed awal (`schema_mysql.sql`) sebelum dan sesudah pengujian selesai.

## Reset Database dan Volume Docker

Apabila ingin menghapus seluruh data pengujian dan mengulang inisialisasi database dari awal:

```bash
docker compose down -v
docker compose up -d --build
```

Untuk inspeksi langsung lewat klien SQL di dalam container MySQL:

```bash
docker compose exec db sh -c 'mysql -u root -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'
```

## Troubleshooting

- **Port sudah digunakan (`address already in use`):** Ubah `APP_PORT`, `DB_PORT`, atau `ADMINER_PORT` pada `.env`, lalu jalankan ulang.
- **Docker daemon tidak aktif / permission denied:** Pastikan layanan `docker` berjalan (`sudo systemctl start docker`) dan pengguna tergabung dalam grup `docker`.
- **Perubahan password di `.env` tidak berlaku pada container `db` lama:** MySQL hanya membaca `MYSQL_ROOT_PASSWORD` saat volume pertama kali dibuat. Jalankan `docker compose down -v` untuk membuat ulang volume dengan password baru.
