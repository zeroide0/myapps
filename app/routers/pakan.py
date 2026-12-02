"""Core Module: Log Pakan Harian & Automatic 3% Biomass Dosage Calculation (UC-02, UC-05)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import SessionUser, require_user
from app.database.connection import execute, fetch_all
from app.services.aquaculture import fetch_active_cycle_summaries

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/pakan")


def _render_pakan(
    request: Request,
    user: SessionUser,
    *,
    selected_siklus_id: int | None = None,
    filter_kolam_id: int | None = None,
    q: str = "",
    error: str | None = None,
    warning: str | None = None,
    success: str | None = None,
    show_overfeed_confirm: bool = False,
    last_berat: str = "",
    status_code: int = status.HTTP_200_OK,
):
    cycles = fetch_active_cycle_summaries()
    if selected_siklus_id is None and cycles:
        selected_siklus_id = int(cycles[0]["id_siklus"])
    selected_cycle = next((c for c in cycles if int(c["id_siklus"]) == selected_siklus_id), cycles[0] if cycles else None)

    jenis_pakan = fetch_all("SELECT * FROM jenis_pakan ORDER BY id_pakan ASC")

    where = []
    params: list[object] = []
    if filter_kolam_id:
        where.append("k.id_kolam = %s")
        params.append(filter_kolam_id)
    if q.strip():
        where.append("(k.nama_kolam LIKE %s OR jp.kode_pakan LIKE %s OR COALESCE(lp.catatan, '') LIKE %s)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like])
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    logs = fetch_all(
        f"""
        SELECT lp.*, k.nama_kolam, k.kode_kolam, jp.kode_pakan, jp.nama_pakan, u.nama_lengkap AS nama_operator
        FROM log_pakan_harian lp
        JOIN siklus_budidaya s ON s.id_siklus = lp.id_siklus
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN jenis_pakan jp ON jp.id_pakan = lp.id_pakan
        JOIN pengguna u ON u.id_pengguna = lp.id_operator
        {where_sql}
        ORDER BY lp.tanggal_pakan DESC, lp.id_log_pakan DESC
        LIMIT 30
        """,
        tuple(params),
    )
    all_kolam = fetch_all("SELECT id_kolam, kode_kolam, nama_kolam FROM kolam ORDER BY id_kolam ASC")

    return templates.TemplateResponse(
        request,
        "pakan.html",
        {
            "user": user,
            "active_nav": "pakan",
            "cycles": cycles,
            "selected_cycle": selected_cycle,
            "selected_siklus_id": int(selected_cycle["id_siklus"]) if selected_cycle else None,
            "jenis_pakan": jenis_pakan,
            "logs": logs,
            "all_kolam": all_kolam,
            "filter_kolam_id": filter_kolam_id,
            "q": q,
            "today": date.today().isoformat(),
            "error": error,
            "warning": warning,
            "success": success,
            "show_overfeed_confirm": show_overfeed_confirm,
            "last_berat": last_berat,
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
def pakan_page(
    request: Request,
    siklus_id: int | None = None,
    kolam_id: int | None = None,
    q: str = "",
    msg: str | None = None,
    user: SessionUser = Depends(require_user),
):
    return _render_pakan(
        request,
        user,
        selected_siklus_id=siklus_id,
        filter_kolam_id=kolam_id,
        q=q,
        success=msg,
    )


@router.post("/create", response_class=HTMLResponse)
def pakan_create(
    request: Request,
    id_siklus: int = Form(...),
    id_pakan: int = Form(...),
    tanggal_pakan: str = Form(...),
    waktu_pemberian: str = Form("Gabungan"),
    berat_pakan_kg: float = Form(...),
    catatan: str = Form(""),
    konfirmasi_overfeeding: str | None = Form(None),
    user: SessionUser = Depends(require_user),
):
    cycles = fetch_active_cycle_summaries()
    cycle = next((c for c in cycles if int(c["id_siklus"]) == id_siklus), None)
    if not cycle:
        return _render_pakan(
            request,
            user,
            error="Siklus budi daya aktif tidak ditemukan.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if berat_pakan_kg <= 0:
        return _render_pakan(
            request,
            user,
            selected_siklus_id=id_siklus,
            error="Validasi NFR-05 gagal: Berat pakan harus bernilai lebih besar dari 0 kg.",
            last_berat=str(berat_pakan_kg),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    max_4 = float(cycle["dosis_4_kg"])
    if berat_pakan_kg > max_4 and not konfirmasi_overfeeding:
        return _render_pakan(
            request,
            user,
            selected_siklus_id=id_siklus,
            warning=(
                f"Peringatan Overfeeding (BR-02): Input {berat_pakan_kg:.2f} kg melebihi batas maksimal 4% biomassa "
                f"({max_4:.2f} kg). Kurangi takaran atau centang konfirmasi khusus di bawah jika pemberian disengaja."
            ),
            show_overfeed_confirm=True,
            last_berat=str(berat_pakan_kg),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    note_clean = catatan.strip() or (
        "Konfirmasi khusus overfeeding (>4% biomassa)" if berat_pakan_kg > max_4 else "Pemberian pakan harian terukur"
    )
    execute(
        """
        INSERT INTO log_pakan_harian
          (id_siklus, id_pakan, id_operator, tanggal_pakan, waktu_pemberian, berat_pakan_kg, estimasi_biomassa_kg, catatan)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            id_siklus,
            id_pakan,
            user.id_pengguna,
            tanggal_pakan,
            waktu_pemberian if waktu_pemberian in ("Pagi", "Sore", "Gabungan") else "Gabungan",
            berat_pakan_kg,
            float(cycle["biomassa_kg"]),
            note_clean,
        ),
    )
    return RedirectResponse(
        f"/pakan?siklus_id={id_siklus}&msg=Log+pakan+{berat_pakan_kg:.2f}+kg+berhasil+disimpan+ke+MySQL.",
        status_code=status.HTTP_303_SEE_OTHER,
    )
