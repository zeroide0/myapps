"""MySQL 8.0 parameterized database connection helpers using PyMySQL."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import pymysql
from pymysql.cursors import DictCursor

from app.config import settings


def get_connection(database: str | None = None) -> pymysql.connections.Connection:
    return pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database=settings.db_name if database is None else database,
        charset=settings.db_charset,
        cursorclass=DictCursor,
        autocommit=False,
    )


@contextmanager
def transaction() -> Iterator[DictCursor]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(sql: str, params: tuple[Any, ...] | dict[str, Any] = ()) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())
    finally:
        conn.close()


def fetch_one(sql: str, params: tuple[Any, ...] | dict[str, Any] = ()) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()
    finally:
        conn.close()


def execute(sql: str, params: tuple[Any, ...] | dict[str, Any] = ()) -> int:
    with transaction() as cur:
        cur.execute(sql, params)
        return int(cur.lastrowid)


def ping_database() -> tuple[str, int]:
    row = fetch_one("SELECT VERSION() AS ver, (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = %s) AS tbl_count", (settings.db_name,))
    if not row:
        raise RuntimeError("Database unreachable")
    return str(row["ver"]), int(row["tbl_count"])
