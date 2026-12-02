"""Siklus Tebar Benih router (UC-01 & BR-01 >= 5.0 cm validation)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import SessionUser, require_user
from app.database.connection import execute, fetch_all, fetch_one, transaction

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/siklus")


def _render_siklus(
    request: Request,
    user: SessionUser,
    *,
    error: str | None = None,
    success: str | None = None,
    status_filter: str = "all",
    status_code: int = status.HTTP_200_OK,
):
    where_sql = ""
    params: tuple[object, ...] = ()
    if status_filter in ("Aktif", "Selesai"):
        where_sql = "WHERE s.status_siklus = %s"
        params = (status_filter,)

    siklus_list = fetch_all(
        f"""
        SELECT s.*, k.kode_kolam, k.nama_kolam, p.nama_lengkap AS nama_operator
        FROM siklus_budidaya s
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN pengguna p ON p.id_pengguna = s.id_operator
        {where_sql}
        ORDER BY s.id_siklus DESC
        """,
        params,
    )
    available_pools = fetch_all(
        """
        SELECT k.*
        FROM kolam k
        WHERE k.status_aktif = 1
          AND NOT EXISTS (
            SELECT 1 FROM siklus_budidaya s
            WHERE s.id_kolam = k.id_kolam AND s.status_siklus = 'Aktif'
          )
        ORDER BY k.id_kolam ASC
        """
    )
    return templates.TemplateResponse(
        request,
        "siklus.html",
        {
            "user": user,
            "active_nav": "siklus",
            "siklus_list": siklus_list,
            "available_pools": available_pools,
            "error": error,
            "success": success,
            "status_filter": status_filter,
            "today": date.today().isoformat(),
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
def list_siklus(
    request: Request,
    status_filter: str = "all",
    msg: str | None = None,
    err: str | None = None,
    user: SessionUser = Depends(require_user),
):
    return _render_siklus(request, user, error=err, success=msg, status_filter=status_filter)


@router.post("/create", response_class=HTMLResponse)
def create_siklus(
    request: Request,
    id_kolam: int = Form(...),
    tanggal_tebar: str = Form(...),
    jumlah_tebar_awal: int = Form(...),
    ukuran_awal_cm: float = Form(...),
    bobot_rata_awal_gram: float = Form(...),
    user: SessionUser = Depends(require_user),
):
    if ukuran_awal_cm < 5.0:
        return _render_siklus(
            request,
            user,
            error="Validasi BR-01 gagal: Ukuran bibit gurame minimal 5.0 cm (standar tebar siap pelet 7-8 cm).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if jumlah_tebar_awal <= 0 or bobot_rata_awal_gram <= 0:
        return _render_siklus(
            request,
            user,
            error="Validasi NFR-05 gagal: Jumlah tebar dan bobot awal harus lebih besar dari 0.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    kolam = fetch_one("SELECT id_kolam, kapasitas_ekor, nama_kolam FROM kolam WHERE id_kolam = %s", (id_kolam,))
    if not kolam:
        return _render_siklus(request, user, error="Kolam tujuan tidak ditemukan.", status_code=status.HTTP_404_NOT_FOUND)
    if jumlah_tebar_awal > int(kolam["kapasitas_ekor"]):
        return _render_siklus(
            request,
            user,
            error=f"Jumlah tebar ({jumlah_tebar_awal} ekor) melebihi kapasitas maksimal {kolam['nama_kolam']} ({kolam['kapasitas_ekor']} ekor).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    active = fetch_one(
        "SELECT id_siklus FROM siklus_budidaya WHERE id_kolam = %s AND status_siklus = 'Aktif'",
        (id_kolam,),
    )
    if active:
        return _render_siklus(
            request,
            user,
            error=f"Kolam {kolam['nama_kolam']} masih memiliki siklus aktif (#{active['id_siklus']}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    with transaction() as cur:
        cur.execute(
            """
            INSERT INTO siklus_budidaya
              (id_kolam, id_operator, tanggal_tebar, jumlah_tebar_awal, populasi_saat_ini, ukuran_awal_cm, bobot_rata_awal_gram, status_siklus)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'Aktif')
            """,
            (id_kolam, user.id_pengguna, tanggal_tebar, jumlah_tebar_awal, jumlah_tebar_awal, ukuran_awal_cm, bobot_rata_awal_gram),
        )
        new_id = int(cur.lastrowid)
        cur.execute(
            """
            INSERT INTO sampling_bobot (id_siklus, id_operator, tanggal_sampling, bobot_rata_gram, panjang_rata_cm, catatan)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (new_id, user.id_pengguna, tanggal_tebar, bobot_rata_awal_gram, ukuran_awal_cm, "Sampling awal saat tebar benih"),
        )
        cur.execute(
            """
            INSERT INTO log_kualitas_air (id_siklus, id_operator, tanggal_cek, warna_air, bau_amonia, status_sirkulasi_air, catatan)
            VALUES (%s, %s, %s, 'Hijau Cerah Stabil', 'Normal', 1, 'Air pengisian awal tebar benih')
            """,
            (new_id, user.id_pengguna, tanggal_tebar),
        )

    return RedirectResponse("/siklus?msg=Siklus+tebar+benih+baru+berhasil+dimulai.", status_code=status.HTTP_303_SEE_OTHER)
