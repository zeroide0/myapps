"""Master Data Kolam CRUD router (Create, Read, Update, Delete with FK guard)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import pymysql

from app.auth import SessionUser, require_user
from app.database.connection import execute, fetch_all, fetch_one

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/kolam")


def _render_kolam(
    request: Request,
    user: SessionUser,
    *,
    error: str | None = None,
    success: str | None = None,
    edit_id: int | None = None,
    q: str = "",
    status_filter: str = "all",
    sort_by: str = "id",
    status_code: int = status.HTTP_200_OK,
):
    where = []
    params: list[object] = []
    if q.strip():
        where.append("(k.kode_kolam LIKE %s OR k.nama_kolam LIKE %s)")
        like = f"%{q.strip()}%"
        params.extend([like, like])
    if status_filter == "aktif":
        where.append("k.status_aktif = 1")
    elif status_filter == "nonaktif":
        where.append("k.status_aktif = 0")

    order_whitelist = {
        "id": "k.id_kolam ASC",
        "kapasitas_desc": "k.kapasitas_ekor DESC",
        "luas_desc": "k.luas_m2 DESC",
        "nama": "k.nama_kolam ASC",
    }
    order_sql = order_whitelist.get(sort_by, "k.id_kolam ASC")

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    rows = fetch_all(
        f"""
        SELECT k.*,
               (SELECT COUNT(*) FROM siklus_budidaya s WHERE s.id_kolam = k.id_kolam) AS jumlah_siklus
        FROM kolam k
        {where_sql}
        ORDER BY {order_sql}
        """,
        tuple(params),
    )
    edit_row = fetch_one("SELECT * FROM kolam WHERE id_kolam = %s", (edit_id,)) if edit_id else None
    return templates.TemplateResponse(
        request,
        "kolam.html",
        {
            "user": user,
            "active_nav": "kolam",
            "kolam_list": rows,
            "edit_row": edit_row,
            "error": error,
            "success": success,
            "q": q,
            "status_filter": status_filter,
            "sort_by": sort_by,
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
def list_kolam(
    request: Request,
    edit_id: int | None = None,
    q: str = "",
    status_filter: str = "all",
    sort_by: str = "id",
    msg: str | None = None,
    err: str | None = None,
    user: SessionUser = Depends(require_user),
):
    return _render_kolam(
        request, user, error=err, success=msg, edit_id=edit_id, q=q, status_filter=status_filter, sort_by=sort_by
    )


@router.post("/create", response_class=HTMLResponse)
def create_kolam(
    request: Request,
    kode_kolam: str = Form(...),
    nama_kolam: str = Form(...),
    jenis_konstruksi: str = Form(...),
    luas_m2: float = Form(...),
    kapasitas_ekor: int = Form(...),
    user: SessionUser = Depends(require_user),
):
    kode = kode_kolam.strip().upper()
    nama = nama_kolam.strip()
    if not kode or not nama or jenis_konstruksi not in ("Tanah", "Terpal", "Beton"):
        return _render_kolam(
            request, user,
            error="Kode kolam, nama kolam, dan jenis konstruksi wajib valid.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if luas_m2 <= 0 or kapasitas_ekor <= 0:
        return _render_kolam(
            request, user,
            error="Validasi NFR-05 gagal: Luas kolam (m2) dan kapasitas tebar harus bernilai positif (> 0).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    try:
        execute(
            "INSERT INTO kolam (kode_kolam, nama_kolam, jenis_konstruksi, luas_m2, kapasitas_ekor, status_aktif) "
            "VALUES (%s, %s, %s, %s, %s, 1)",
            (kode, nama, jenis_konstruksi, luas_m2, kapasitas_ekor),
        )
    except pymysql.IntegrityError:
        return _render_kolam(
            request, user,
            error=f"Kode kolam '{kode}' sudah digunakan. Gunakan kode unik lain.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return RedirectResponse(f"/kolam?msg=Kolam+{kode}+berhasil+ditambahkan.", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{id_kolam}/update", response_class=HTMLResponse)
def update_kolam(
    request: Request,
    id_kolam: int,
    kode_kolam: str = Form(...),
    nama_kolam: str = Form(...),
    jenis_konstruksi: str = Form(...),
    luas_m2: float = Form(...),
    kapasitas_ekor: int = Form(...),
    status_aktif: int = Form(1),
    user: SessionUser = Depends(require_user),
):
    kode = kode_kolam.strip().upper()
    nama = nama_kolam.strip()
    if jenis_konstruksi not in ("Tanah", "Terpal", "Beton"):
        return _render_kolam(
            request, user,
            error="Jenis konstruksi harus berupa Tanah, Terpal, atau Beton.",
            edit_id=id_kolam,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if not kode or not nama or luas_m2 <= 0 or kapasitas_ekor <= 0:
        return _render_kolam(
            request, user,
            error="Validasi gagal: Nama, luas (>0), dan kapasitas (>0) kolam wajib diisi dengan benar.",
            edit_id=id_kolam,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    try:
        execute(
            "UPDATE kolam SET kode_kolam=%s, nama_kolam=%s, jenis_konstruksi=%s, luas_m2=%s, kapasitas_ekor=%s, status_aktif=%s "
            "WHERE id_kolam=%s",
            (kode, nama, jenis_konstruksi, luas_m2, kapasitas_ekor, 1 if status_aktif else 0, id_kolam),
        )
    except pymysql.IntegrityError:
        return _render_kolam(
            request, user,
            error=f"Kode kolam '{kode}' sudah terdaftar pada kolam lain.",
            edit_id=id_kolam,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return RedirectResponse(f"/kolam?msg=Data+kolam+{kode}+berhasil+diperbarui.", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{id_kolam}/delete", response_class=HTMLResponse)
def delete_kolam(
    request: Request,
    id_kolam: int,
    user: SessionUser = Depends(require_user),
):
    used = fetch_one("SELECT COUNT(*) AS cnt FROM siklus_budidaya WHERE id_kolam = %s", (id_kolam,))
    if used and int(used["cnt"]) > 0:
        return _render_kolam(
            request, user,
            error="Penghapusan ditolak (Integritas Foreign Key): Kolam ini memiliki riwayat siklus budi daya.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    execute("DELETE FROM kolam WHERE id_kolam = %s", (id_kolam,))
    return RedirectResponse("/kolam?msg=Data+kolam+berhasil+dihapus.", status_code=status.HTTP_303_SEE_OTHER)
