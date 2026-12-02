"""Multi-Keranjang Panen, Rekonsiliasi Tara (BR-05/UC-14), Cash COD (BR-06), & Auto-FCR (BR-07)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import SessionUser, require_admin
from app.database.connection import fetch_all, fetch_one, transaction
from app.services.aquaculture import calc_fcr, calc_netto_weights, fetch_active_cycle_summaries

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/panen")


def _render_panen(
    request: Request,
    user: SessionUser,
    *,
    siklus_id: int | None = None,
    q: str = "",
    error: str | None = None,
    success: str | None = None,
    status_code: int = status.HTTP_200_OK,
):
    cycles = fetch_active_cycle_summaries()
    if siklus_id is None and cycles:
        ready = max(cycles, key=lambda c: float(c["bobot_terakhir_gram"]))
        siklus_id = int(ready["id_siklus"])

    tengkulak_list = fetch_all("SELECT * FROM tengkulak ORDER BY id_tengkulak ASC")

    where = ""
    params: tuple[object, ...] = ()
    if q.strip():
        where = "WHERE (p.kode_transaksi LIKE %s OR k.nama_kolam LIKE %s OR t.nama_tengkulak LIKE %s)"
        like = f"%{q.strip()}%"
        params = (like, like, like)

    panen_history = fetch_all(
        f"""
        SELECT p.*, k.nama_kolam, t.nama_tengkulak, ef.fcr_akhir
        FROM penjualan_panen p
        JOIN siklus_budidaya s ON s.id_siklus = p.id_siklus
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN tengkulak t ON t.id_tengkulak = p.id_tengkulak
        LEFT JOIN evaluasi_siklus_fcr ef ON ef.id_siklus = p.id_siklus
        {where}
        ORDER BY p.id_panen DESC
        """,
        params,
    )

    return templates.TemplateResponse(
        request,
        "panen.html",
        {
            "user": user,
            "active_nav": "panen",
            "cycles": cycles,
            "selected_siklus_id": siklus_id,
            "tengkulak_list": tengkulak_list,
            "panen_history": panen_history,
            "q": q,
            "today": date.today().isoformat(),
            "error": error,
            "success": success,
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
def panen_page(
    request: Request,
    siklus_id: int | None = None,
    q: str = "",
    msg: str | None = None,
    user: SessionUser = Depends(require_admin),
):
    return _render_panen(request, user, siklus_id=siklus_id, q=q, success=msg)


@router.post("/create", response_class=HTMLResponse)
def create_panen(
    request: Request,
    id_siklus: int = Form(...),
    id_tengkulak: int = Form(...),
    tanggal_panen: str = Form(...),
    harga_per_kg: float = Form(...),
    bruto: list[float] = Form(...),
    tara: list[float] = Form(...),
    user: SessionUser = Depends(require_admin),
):
    if harga_per_kg <= 0:
        return _render_panen(
            request, user, siklus_id=id_siklus,
            error="Validasi NFR-05 gagal: Harga jual per kg harus lebih besar dari Rp 0.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if len(bruto) != len(tara) or not bruto:
        return _render_panen(
            request, user, siklus_id=id_siklus,
            error="Data keranjang tidak lengkap. Minimal harus ada satu baris keranjang Bruto dan Tara.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        sum_bruto, sum_tara, sum_netto, details = calc_netto_weights(list(zip(bruto, tara)))
    except ValueError as exc:
        return _render_panen(
            request, user, siklus_id=id_siklus,
            error=str(exc),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    total_rp = round(sum_netto * float(harga_per_kg), 2)

    try:
        with transaction() as cur:
            cur.execute(
                "SELECT id_siklus, jumlah_tebar_awal, bobot_rata_awal_gram, status_siklus FROM siklus_budidaya WHERE id_siklus = %s FOR UPDATE",
                (id_siklus,),
            )
            cyc = cur.fetchone()
            if not cyc or cyc["status_siklus"] != "Aktif":
                return _render_panen(
                    request, user, siklus_id=id_siklus,
                    error="Siklus tidak ditemukan atau sudah selesai dipanen sebelumnya.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            cur.execute("SELECT COALESCE(SUM(berat_pakan_kg), 0) AS tot_pakan FROM log_pakan_harian WHERE id_siklus = %s", (id_siklus,))
            tot_pakan = float(cur.fetchone()["tot_pakan"])
            bobot_benih_awal_kg = round((int(cyc["jumlah_tebar_awal"]) * float(cyc["bobot_rata_awal_gram"])) / 1000.0, 2)
            fcr_akhir = calc_fcr(tot_pakan, sum_netto, bobot_benih_awal_kg)

            cur.execute("SELECT COALESCE(MAX(id_panen), 0) + 1 AS next_id FROM penjualan_panen")
            next_id = int(cur.fetchone()["next_id"])
            kode_tx = f"PN-{date.today().year}-{next_id:04d}"

            cur.execute(
                """
                INSERT INTO penjualan_panen
                  (kode_transaksi, id_siklus, id_tengkulak, id_admin, tanggal_panen,
                   total_bruto_kg, total_tara_kg, total_netto_kg, harga_per_kg, total_nilai_tunai,
                   metode_bayar, status_bayar)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Tunai', 'Lunas')
                """,
                (kode_tx, id_siklus, id_tengkulak, user.id_pengguna, tanggal_panen,
                 sum_bruto, sum_tara, sum_netto, harga_per_kg, total_rp),
            )
            id_panen = int(cur.lastrowid)

            for d in details:
                cur.execute(
                    """
                    INSERT INTO detail_timbangan_panen
                      (id_panen, no_urut_keranjang, berat_bruto_kg, berat_tara_kg, berat_netto_kg)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (id_panen, d["no"], d["bruto"], d["tara"], d["netto"]),
                )

            cur.execute(
                """
                INSERT INTO evaluasi_siklus_fcr
                  (id_siklus, total_pakan_kg, total_panen_netto_kg, bobot_benih_awal_kg, fcr_akhir, tanggal_evaluasi)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (id_siklus, tot_pakan, sum_netto, bobot_benih_awal_kg, fcr_akhir, tanggal_panen),
            )
            cur.execute(
                "UPDATE siklus_budidaya SET status_siklus = 'Selesai', tanggal_selesai = %s WHERE id_siklus = %s",
                (tanggal_panen, id_siklus),
            )
    except ValueError as exc:
        return _render_panen(
            request, user, siklus_id=id_siklus, error=str(exc), status_code=status.HTTP_400_BAD_REQUEST
        )

    return RedirectResponse(f"/panen/{id_panen}/nota?saved=1", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/{id_panen}/nota", response_class=HTMLResponse)
def nota_panen(
    request: Request,
    id_panen: int,
    saved: int = 0,
    user: SessionUser = Depends(require_admin),
):
    header = fetch_one(
        """
        SELECT p.*, s.tanggal_tebar, k.nama_kolam, k.kode_kolam,
               t.nama_tengkulak, t.no_hp AS hp_tengkulak, t.wilayah_asal,
               u.nama_lengkap AS nama_admin, ef.total_pakan_kg, ef.fcr_akhir
        FROM penjualan_panen p
        JOIN siklus_budidaya s ON s.id_siklus = p.id_siklus
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN tengkulak t ON t.id_tengkulak = p.id_tengkulak
        JOIN pengguna u ON u.id_pengguna = p.id_admin
        LEFT JOIN evaluasi_siklus_fcr ef ON ef.id_siklus = p.id_siklus
        WHERE p.id_panen = %s
        """,
        (id_panen,),
    )
    if not header:
        return RedirectResponse("/panen", status_code=status.HTTP_303_SEE_OTHER)
    details = fetch_all(
        "SELECT * FROM detail_timbangan_panen WHERE id_panen = %s ORDER BY no_urut_keranjang ASC",
        (id_panen,),
    )
    return templates.TemplateResponse(
        request,
        "nota_panen.html",
        {
            "user": user,
            "active_nav": "panen",
            "header": header,
            "details": details,
            "saved": saved,
        },
    )
