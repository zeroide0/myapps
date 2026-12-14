"""Bootstrap helpers: .env initialization, Docker Compose DB startup, MySQL readiness, and schema setup."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import time

import pymysql

SCHEMA_PATH = Path(__file__).resolve().parent / "schema_mysql.sql"
EXPECTED_TABLES = 12


def ensure_env_file(base_dir: Path) -> bool:
    """Copy .env.example to .env if .env does not exist yet. Returns True if newly created."""
    env_file = base_dir / ".env"
    example_file = base_dir / ".env.example"
    if not env_file.exists() and example_file.exists():
        shutil.copyfile(example_file, env_file)
        return True
    return False


def _detect_compose_cmd() -> list[str]:
    if shutil.which("docker"):
        probe = subprocess.run(
            ["docker", "compose", "version"],
            capture_output=True,
            text=True,
        )
        if probe.returncode == 0:
            return ["docker", "compose"]
    if shutil.which("docker-compose"):
        return ["docker-compose"]
    raise RuntimeError(
        "Docker CLI atau Docker Compose tidak ditemukan pada sistem ini. "
        "Pasang Docker Engine dan Docker Compose plugin untuk mode AUTO_DOCKER=true, "
        "atau set AUTO_DOCKER=false dan arahkan DB_HOST/DB_PORT di berkas .env ke server MySQL yang sudah berjalan."
    )


def start_docker_services(base_dir: Path, services: tuple[str, ...] = ("db", "adminer")) -> None:
    """Start required Docker Compose services (MySQL + Adminer) in detached mode."""
    cmd = [*_detect_compose_cmd(), "up", "-d", *services]
    print(f"[setup] Menjalankan layanan Docker: {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=str(base_dir), capture_output=True, text=True)
    if res.returncode != 0:
        detail = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(
            f"Gagal menjalankan container Docker ({' '.join(cmd)}). "
            f"Pastikan Docker daemon aktif dan pengguna memiliki izin akses Docker.\nDetail: {detail}"
        )


def wait_for_mysql(timeout_sec: int = 60, interval_sec: float = 1.5) -> None:
    """Wait until MySQL accepts connections on configured DB_HOST:DB_PORT."""
    from app.config import settings
    from app.database.connection import get_connection

    deadline = time.monotonic() + timeout_sec
    last_err: Exception | None = None
    attempt = 0

    while time.monotonic() < deadline:
        attempt += 1
        try:
            conn = get_connection(database="")
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                return
            finally:
                conn.close()
        except Exception as exc:
            last_err = exc
            if attempt == 1 or attempt % 4 == 0:
                print(f"[setup] Menunggu MySQL siap di {settings.db_host}:{settings.db_port} ...")
            time.sleep(interval_sec)

    raise RuntimeError(
        f"MySQL di {settings.db_host}:{settings.db_port} tidak merespons setelah {timeout_sec} detik. "
        f"Kesalahan terakhir: {last_err}"
    )


def _split_sql_statements(sql_text: str) -> list[str]:
    statements: list[str] = []
    buf: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        buf.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(buf))
            buf.clear()
    return statements


def ensure_schema() -> int:
    """Verify required database and tables exist; apply schema_mysql.sql automatically if empty."""
    from app.config import settings
    from app.database.connection import get_connection

    conn = get_connection(database="")
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM information_schema.tables WHERE table_schema = %s",
                (settings.db_name,),
            )
            count = int(cur.fetchone()["cnt"])
            if count >= EXPECTED_TABLES:
                return count

            print(f"[setup] Database '{settings.db_name}' belum lengkap ({count}/{EXPECTED_TABLES} tabel). Mengimpor schema_mysql.sql ...")
            sql_text = SCHEMA_PATH.read_text(encoding="utf-8")
            if settings.db_name != "simba_gurame":
                sql_text = sql_text.replace("simba_gurame", settings.db_name)
            for stmt in _split_sql_statements(sql_text):
                cur.execute(stmt)
        conn.commit()

        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM information_schema.tables WHERE table_schema = %s",
                (settings.db_name,),
            )
            final_count = int(cur.fetchone()["cnt"])
            print(f"[setup] Inisialisasi schema selesai ({final_count} tabel siap pada database '{settings.db_name}').")
            return final_count
    except pymysql.MySQLError:
        conn.rollback()
        raise
    finally:
        conn.close()
