"""Master Data Tengkulak CRUD router (Admin / Pemilik A-02 only)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import SessionUser, require_admin
from app.database.connection import execute, fetch_all, fetch_one

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/tengkulak")


def _render_tengkulak(
    request: Request,
    user: SessionUser,
    *,
    q: str = "",
    edit_id: int | None = None,
    error: str | None = None,
    success: str | None = None,
    status_code: int = status.HTTP_200_OK,
):
    where = ""
    params: tuple[object, ...] = ()
    if q.strip():
        where = "WHERE (t.nama_tengkulak LIKE %s OR t.wilayah_asal LIKE %s)"
        like = f"%{q.strip()}%"
        params = (like, like)
    rows = fetch_all(
        f"""
        SELECT t.*, (SELECT COUNT(*) FROM penjualan_panen p WHERE p.id_tengkulak = t.id_tengkulak) AS jumlah_transaksi
        FROM tengkulak t
        {where}
        ORDER BY t.id_tengkulak ASC
        """,
        params,
    )
    edit_row = fetch_one("SELECT * FROM tengkulak WHERE id_tengkulak = %s", (edit_id,)) if edit_id else None
    return templates.TemplateResponse(
        request,
        "tengkulak.html",
        {
            "user": user,
            "active_nav": "tengkulak",
            "tengkulak_list": rows,
            "edit_row": edit_row,
            "q": q,
            "error": error,
            "success": success,
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
def list_tengkulak(
    request: Request,
    q: str = "",
    edit_id: int | None = None,
    msg: str | None = None,
    user: SessionUser = Depends(require_admin),
):
    return _render_tengkulak(request, user, q=q, edit_id=edit_id, success=msg)


@router.post("/create", response_class=HTMLResponse)
def create_tengkulak(
    request: Request,
    nama_tengkulak: str = Form(...),
    no_hp: str = Form(...),
    wilayah_asal: str = Form(...),
    user: SessionUser = Depends(require_admin),
):
    if not nama_tengkulak.strip() or not no_hp.strip() or not wilayah_asal.strip():
        return _render_tengkulak(
            request, user, error="Nama mitra, nomor HP, dan wilayah asal wajib diisi.", status_code=status.HTTP_400_BAD_REQUEST
        )
    execute(
        "INSERT INTO tengkulak (nama_tengkulak, no_hp, wilayah_asal) VALUES (%s, %s, %s)",
        (nama_tengkulak.strip(), no_hp.strip(), wilayah_asal.strip()),
    )
    return RedirectResponse("/tengkulak?msg=Mitra+tengkulak+baru+berhasil+ditambahkan.", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{id_tengkulak}/update", response_class=HTMLResponse)
def update_tengkulak(
    request: Request,
    id_tengkulak: int,
    nama_tengkulak: str = Form(""),
    no_hp: str = Form(""),
    wilayah_asal: str = Form(""),
    user: SessionUser = Depends(require_admin),
):
    if not nama_tengkulak.strip() or not no_hp.strip() or not wilayah_asal.strip():
        return _render_tengkulak(
            request,
            user,
            edit_id=id_tengkulak,
            error="Nama mitra tengkulak, nomor HP, dan wilayah asal tidak boleh kosong.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    execute(
        "UPDATE tengkulak SET nama_tengkulak=%s, no_hp=%s, wilayah_asal=%s WHERE id_tengkulak=%s",
        (nama_tengkulak.strip(), no_hp.strip(), wilayah_asal.strip(), id_tengkulak),
    )
    return RedirectResponse("/tengkulak?msg=Data+tengkulak+berhasil+diperbarui.", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{id_tengkulak}/delete", response_class=HTMLResponse)
def delete_tengkulak(
    request: Request,
    id_tengkulak: int,
    user: SessionUser = Depends(require_admin),
):
    used = fetch_one("SELECT COUNT(*) AS c FROM penjualan_panen WHERE id_tengkulak = %s", (id_tengkulak,))
    if used and int(used["c"]) > 0:
        return _render_tengkulak(
            request,
            user,
            error="Penghapusan ditolak (Foreign Key): Mitra tengkulak sudah memiliki riwayat nota panen.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    execute("DELETE FROM tengkulak WHERE id_tengkulak = %s", (id_tengkulak,))
    return RedirectResponse("/tengkulak?msg=Mitra+tengkulak+berhasil+dihapus.", status_code=status.HTTP_303_SEE_OTHER)
