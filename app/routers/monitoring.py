"""Integrated Daily Monitoring Router: Sampling Bobot (UC-04), Mortalitas (UC-03), Kualitas Air (UC-06/13)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import SessionUser, require_user
from app.database.connection import execute, fetch_all, fetch_one, transaction
from app.services.aquaculture import fetch_active_cycle_summaries

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/monitoring")


def _render_monitoring(
    request: Request,
    user: SessionUser,
    *,
    tab: str = "sampling",
    siklus_id: int | None = None,
    q: str = "",
    error: str | None = None,
    success: str | None = None,
    status_code: int = status.HTTP_200_OK,
):
    active_tab = tab if tab in ("sampling", "mortalitas", "air") else "sampling"
    cycles = fetch_active_cycle_summaries()
    if siklus_id is None and cycles:
        siklus_id = int(cycles[0]["id_siklus"])

    like = f"%{q.strip()}%" if q.strip() else "%"

    sampling_logs = fetch_all(
        """
        SELECT sb.*, k.nama_kolam, k.kode_kolam, u.nama_lengkap AS operator_nama
        FROM sampling_bobot sb
        JOIN siklus_budidaya s ON s.id_siklus = sb.id_siklus
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN pengguna u ON u.id_pengguna = sb.id_operator
        WHERE (k.nama_kolam LIKE %s OR COALESCE(sb.catatan, '') LIKE %s)
        ORDER BY sb.tanggal_sampling DESC, sb.id_sampling DESC
        LIMIT 15
        """,
        (like, like),
    )
    mort_logs = fetch_all(
        """
        SELECT lm.*, k.nama_kolam, k.kode_kolam, u.nama_lengkap AS operator_nama
        FROM log_mortalitas lm
        JOIN siklus_budidaya s ON s.id_siklus = lm.id_siklus
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN pengguna u ON u.id_pengguna = lm.id_operator
        WHERE (k.nama_kolam LIKE %s OR lm.dugaan_penyebab LIKE %s)
        ORDER BY lm.tanggal_kejadian DESC, lm.id_mortalitas DESC
        LIMIT 15
        """,
        (like, like),
    )
    air_logs = fetch_all(
        """
        SELECT ka.*, k.nama_kolam, k.kode_kolam, u.nama_lengkap AS operator_nama
        FROM log_kualitas_air ka
        JOIN siklus_budidaya s ON s.id_siklus = ka.id_siklus
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN pengguna u ON u.id_pengguna = ka.id_operator
        WHERE (k.nama_kolam LIKE %s OR ka.warna_air LIKE %s OR COALESCE(ka.catatan, '') LIKE %s)
        ORDER BY ka.tanggal_cek DESC, ka.id_kualitas_air DESC
        LIMIT 15
        """,
        (like, like, like),
    )

    return templates.TemplateResponse(
        request,
        "monitoring.html",
        {
            "user": user,
            "active_nav": "monitoring",
            "tab": active_tab,
            "cycles": cycles,
            "selected_siklus_id": siklus_id,
            "sampling_logs": sampling_logs,
            "mort_logs": mort_logs,
            "air_logs": air_logs,
            "q": q,
            "today": date.today().isoformat(),
            "error": error,
            "success": success,
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
def monitoring_page(
    request: Request,
    tab: str = "sampling",
    siklus_id: int | None = None,
    q: str = "",
    msg: str | None = None,
    err: str | None = None,
    user: SessionUser = Depends(require_user),
):
    return _render_monitoring(request, user, tab=tab, siklus_id=siklus_id, q=q, error=err, success=msg)


@router.post("/sampling", response_class=HTMLResponse)
def add_sampling(
    request: Request,
    id_siklus: int = Form(...),
    tanggal_sampling: str = Form(...),
    bobot_rata_gram: float = Form(...),
    panjang_rata_cm: float = Form(...),
    catatan: str = Form(""),
    user: SessionUser = Depends(require_user),
):
    cyc = fetch_one("SELECT status_siklus FROM siklus_budidaya WHERE id_siklus = %s", (id_siklus,))
    if not cyc or cyc["status_siklus"] != "Aktif":
        return _render_monitoring(
            request, user, tab="sampling", siklus_id=id_siklus,
            error="Validasi siklus gagal: Sampling hanya dapat dicatat pada siklus berstatus Aktif.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if bobot_rata_gram <= 0 or panjang_rata_cm <= 0:
        return _render_monitoring(
            request, user, tab="sampling", siklus_id=id_siklus,
            error="Validasi NFR-05 gagal: Bobot rata-rata (gram) dan panjang (cm) harus > 0.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    execute(
        """
        INSERT INTO sampling_bobot (id_siklus, id_operator, tanggal_sampling, bobot_rata_gram, panjang_rata_cm, catatan)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (id_siklus, user.id_pengguna, tanggal_sampling, bobot_rata_gram, panjang_rata_cm, catatan.strip() or "Sampling berkala"),
    )
    return RedirectResponse(
        f"/monitoring?tab=sampling&siklus_id={id_siklus}&msg=Sampling+bobot+{bobot_rata_gram:.0f}g+tersimpan+dan+biomassa+diperbarui.",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/mortalitas", response_class=HTMLResponse)
def add_mortalitas(
    request: Request,
    id_siklus: int = Form(...),
    tanggal_kejadian: str = Form(...),
    jumlah_mati: int = Form(...),
    dugaan_penyebab: str = Form(...),
    tindakan_penanganan: str = Form(...),
    user: SessionUser = Depends(require_user),
):
    if jumlah_mati <= 0:
        return _render_monitoring(
            request, user, tab="mortalitas", siklus_id=id_siklus,
            error="Validasi NFR-05 gagal: Jumlah ikan mati harus >= 1 ekor.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    with transaction() as cur:
        cur.execute("SELECT populasi_saat_ini, status_siklus FROM siklus_budidaya WHERE id_siklus = %s FOR UPDATE", (id_siklus,))
        row = cur.fetchone()
        if not row or row["status_siklus"] != "Aktif":
            return _render_monitoring(
                request, user, tab="mortalitas", siklus_id=id_siklus,
                error="Siklus aktif tidak ditemukan.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        pop_now = int(row["populasi_saat_ini"])
        if jumlah_mati > pop_now:
            return _render_monitoring(
                request, user, tab="mortalitas", siklus_id=id_siklus,
                error=f"Validasi BR-04 gagal: Jumlah mortalitas ({jumlah_mati} ekor) melebihi populasi hidup saat ini ({pop_now} ekor).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        cur.execute(
            """
            INSERT INTO log_mortalitas (id_siklus, id_operator, tanggal_kejadian, jumlah_mati, dugaan_penyebab, tindakan_penanganan)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (id_siklus, user.id_pengguna, tanggal_kejadian, jumlah_mati, dugaan_penyebab.strip(), tindakan_penanganan.strip()),
        )
        cur.execute(
            "UPDATE siklus_budidaya SET populasi_saat_ini = populasi_saat_ini - %s WHERE id_siklus = %s",
            (jumlah_mati, id_siklus),
        )

    return RedirectResponse(
        f"/monitoring?tab=mortalitas&siklus_id={id_siklus}&msg=Mortalitas+{jumlah_mati}+ekor+dicatat+dan+populasi+otomatis+diperbarui.",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/air", response_class=HTMLResponse)
def add_kualitas_air(
    request: Request,
    id_siklus: int = Form(...),
    tanggal_cek: str = Form(...),
    warna_air: str = Form(...),
    bau_amonia: str = Form(...),
    status_sirkulasi_air: int = Form(0),
    catatan: str = Form(""),
    user: SessionUser = Depends(require_user),
):
    cyc = fetch_one("SELECT status_siklus FROM siklus_budidaya WHERE id_siklus = %s", (id_siklus,))
    if not cyc or cyc["status_siklus"] != "Aktif":
        return _render_monitoring(
            request, user, tab="air", siklus_id=id_siklus,
            error="Validasi siklus gagal: Log kualitas air hanya dapat dicatat pada siklus berstatus Aktif.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    amonia_val = bau_amonia if bau_amonia in ("Normal", "Sedang", "Pekat") else "Normal"
    sirk_flag = 1 if status_sirkulasi_air else 0
    if sirk_flag and amonia_val == "Pekat":
        # If water replacement was done today, post-circulation state normalizes ammonia buildup
        amonia_val = "Sedang"

    execute(
        """
        INSERT INTO log_kualitas_air (id_siklus, id_operator, tanggal_cek, warna_air, bau_amonia, status_sirkulasi_air, catatan)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (id_siklus, user.id_pengguna, tanggal_cek, warna_air.strip(), amonia_val, sirk_flag, catatan.strip() or "Pantau kualitas air"),
    )
    return RedirectResponse(
        f"/monitoring?tab=air&siklus_id={id_siklus}&msg=Log+kualitas+air+tersimpan.",
        status_code=status.HTTP_303_SEE_OTHER,
    )
