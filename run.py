"""Entry point runner for SIMBA-GURAME web application with automatic Docker & DB setup."""

from __future__ import annotations

from pathlib import Path
import sys

import uvicorn

from app.database.init_db import (
    ensure_env_file,
    ensure_schema,
    start_docker_services,
    wait_for_mysql,
)

BASE_DIR = Path(__file__).resolve().parent


def main() -> int:
    if ensure_env_file(BASE_DIR):
        print("[setup] Berkas .env tidak ditemukan; menyalin konfigurasi default dari .env.example.")

    # Import settings after .env is guaranteed to exist
    from app.config import settings

    try:
        if not settings.in_docker and settings.auto_docker:
            start_docker_services(BASE_DIR, services=("db", "adminer"))
        wait_for_mysql(timeout_sec=60)
        table_count = ensure_schema()
    except Exception as exc:
        print(f"[error] Inisialisasi lingkungan gagal: {exc}", file=sys.stderr)
        return 1

    print(
        f"[ready] {settings.app_name} berjalan pada http://{settings.app_host}:{settings.app_port}\n"
        f"[ready] Database MySQL: {settings.db_host}:{settings.db_port}/{settings.db_name} ({table_count} tabel)\n"
        f"[ready] Adminer GUI   : http://0.0.0.0:{settings.adminer_port} (Server: db)"
    )
    uvicorn.run("app.main:app", host=settings.app_host, port=settings.app_port, reload=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
