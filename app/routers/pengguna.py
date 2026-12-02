"""User & RBAC Access Management router (Admin / Pemilik A-02 only)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import pymysql

from app.auth import SessionUser, hash_password, require_admin
from app.database.connection import execute, fetch_all

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/pengguna")


def _render_pengguna(
    request: Request,
    user: SessionUser,
    *,
    q: str = "",
    peran_filter: str = "all",
    error: str | None = None,
    success: str | None = None,
    status_code: int = status.HTTP_200_OK,
):
    where = []
    params: list[object] = []
    if q.strip():
        where.append("(nama_lengkap LIKE %s OR email LIKE %s)")
        like = f"%{q.strip()}%"
        params.extend([like, like])
    if peran_filter in ("Operator", "Admin"):
        where.append("peran = %s")
        params.append(peran_filter)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    rows = fetch_all(
        f"SELECT id_pengguna, nama_lengkap, email, peran, no_hp, status_aktif, dibuat_pada "
        f"FROM pengguna {where_sql} ORDER BY id_pengguna ASC",
        tuple(params),
    )
    return templates.TemplateResponse(
        request,
        "pengguna.html",
        {
            "user": user,
            "active_nav": "pengguna",
            "users_list": rows,
            "q": q,
            "peran_filter": peran_filter,
            "error": error,
            "success": success,
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
def list_pengguna(
    request: Request,
    q: str = "",
    peran_filter: str = "all",
    msg: str | None = None,
    user: SessionUser = Depends(require_admin),
):
    return _render_pengguna(request, user, q=q, peran_filter=peran_filter, success=msg)


@router.post("/create", response_class=HTMLResponse)
def create_pengguna(
    request: Request,
    nama_lengkap: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    peran: str = Form(...),
    no_hp: str = Form(...),
    user: SessionUser = Depends(require_admin),
):
    if peran not in ("Operator", "Admin") or len(password) < 6:
        return _render_pengguna(
            request, user,
            error="Peran harus Operator/Admin dan kata sandi minimal 6 karakter.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    try:
        execute(
            "INSERT INTO pengguna (nama_lengkap, email, password_hash, peran, no_hp, status_aktif) "
            "VALUES (%s, %s, %s, %s, %s, 1)",
            (nama_lengkap.strip(), email.strip().lower(), hash_password(password), peran, no_hp.strip()),
        )
    except pymysql.IntegrityError:
        return _render_pengguna(
            request, user, error="Email pengguna sudah terdaftar.", status_code=status.HTTP_400_BAD_REQUEST
        )
    return RedirectResponse("/pengguna?msg=Akun+pengguna+baru+berhasil+ditambahkan.", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{id_pengguna}/toggle", response_class=HTMLResponse)
def toggle_pengguna(
    request: Request,
    id_pengguna: int,
    user: SessionUser = Depends(require_admin),
):
    if id_pengguna == user.id_pengguna:
        return _render_pengguna(
            request, user, error="Akun yang sedang dipakai tidak dapat dinonaktifkan.", status_code=status.HTTP_400_BAD_REQUEST
        )
    execute("UPDATE pengguna SET status_aktif = 1 - status_aktif WHERE id_pengguna = %s", (id_pengguna,))
    return RedirectResponse("/pengguna?msg=Status+aktif+pengguna+diperbarui.", status_code=status.HTTP_303_SEE_OTHER)
