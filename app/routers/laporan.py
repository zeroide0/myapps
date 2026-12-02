"""Reporting, FCR Analytics (UC-08, UC-10), Printable Recap & CSV Export (Admin A-02 only)."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

from app.auth import SessionUser, require_admin
from app.database.connection import fetch_all
from app.services.aquaculture import calc_biomassa_kg

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(prefix="/laporan")


def _build_cycle_report_rows(status_filter: str = "all", tgl_dari: str = "", tgl_sampai: str = "") -> list[dict]:
    where = []
    params: list[object] = []
    if status_filter in ("Aktif", "Selesai"):
        where.append("s.status_siklus = %s")
        params.append(status_filter)
    if tgl_dari:
        where.append("s.tanggal_tebar >= %s")
        params.append(tgl_dari)
    if tgl_sampai:
        where.append("s.tanggal_tebar <= %s")
        params.append(tgl_sampai)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    rows = fetch_all(
        f"""
        SELECT
            s.id_siklus, s.tanggal_tebar, s.tanggal_selesai, s.status_siklus,
            s.jumlah_tebar_awal, s.populasi_saat_ini, s.bobot_rata_awal_gram,
            k.kode_kolam, k.nama_kolam,
            COALESCE(
                (SELECT SUM(lp.berat_pakan_kg) FROM log_pakan_harian lp WHERE lp.id_siklus = s.id_siklus),
                0
            ) AS sum_pakan_kg,
            COALESCE(
                (SELECT sb.bobot_rata_gram FROM sampling_bobot sb
                 WHERE sb.id_siklus = s.id_siklus ORDER BY sb.tanggal_sampling DESC, sb.id_sampling DESC LIMIT 1),
                s.bobot_rata_awal_gram
            ) AS bobot_terakhir_g,
            ef.total_pakan_kg AS eval_pakan_kg,
            ef.total_panen_netto_kg AS eval_panen_kg,
            ef.fcr_akhir AS eval_fcr,
            p.total_nilai_tunai,
            p.harga_per_kg,
            p.kode_transaksi
        FROM siklus_budidaya s
        JOIN kolam k ON k.id_kolam = s.id_kolam
        LEFT JOIN evaluasi_siklus_fcr ef ON ef.id_siklus = s.id_siklus
        LEFT JOIN penjualan_panen p ON p.id_siklus = s.id_siklus
        {where_sql}
        ORDER BY s.id_siklus ASC
        """,
        tuple(params),
    )

    enriched = []
    for r in rows:
        pop = int(r["populasi_saat_ini"])
        bobot_g = float(r["bobot_terakhir_g"])
        benih_awal_kg = (int(r["jumlah_tebar_awal"]) * float(r["bobot_rata_awal_gram"])) / 1000.0
        pakan_kg = float(r["eval_pakan_kg"]) if r["eval_pakan_kg"] is not None else float(r["sum_pakan_kg"])
        netto_kg = float(r["eval_panen_kg"]) if r["eval_panen_kg"] is not None else calc_biomassa_kg(pop, bobot_g)
        if r["eval_fcr"] is not None:
            fcr = float(r["eval_fcr"])
        else:
            gain = max(1.0, netto_kg - benih_awal_kg)
            fcr = round(pakan_kg / gain, 2)
        enriched.append(
            {
                "id_siklus": int(r["id_siklus"]),
                "kode_kolam": r["kode_kolam"],
                "nama_kolam": r["nama_kolam"],
                "tanggal_tebar": str(r["tanggal_tebar"]),
                "status_siklus": r["status_siklus"],
                "pakan_kg": round(pakan_kg, 2),
                "netto_kg": round(netto_kg, 2),
                "fcr": fcr,
                "omzet_rp": float(r["total_nilai_tunai"] or 0),
                "harga_kg": float(r["harga_per_kg"] or 0),
                "kode_transaksi": r["kode_transaksi"] or "-",
            }
        )
    return enriched


@router.get("", response_class=HTMLResponse)
def laporan_page(
    request: Request,
    status_filter: str = "all",
    tgl_dari: str = "",
    tgl_sampai: str = "",
    user: SessionUser = Depends(require_admin),
):
    items = _build_cycle_report_rows(status_filter=status_filter, tgl_dari=tgl_dari, tgl_sampai=tgl_sampai)
    total_omzet = sum(i["omzet_rp"] for i in items)
    finished = [i for i in items if i["status_siklus"] == "Selesai"]
    total_netto_selesai = sum(i["netto_kg"] for i in finished)
    avg_fcr = round(sum(i["fcr"] for i in finished) / len(finished), 2) if finished else 0.0
    max_fcr_axis = max([2.0] + [i["fcr"] for i in items])

    return templates.TemplateResponse(
        request,
        "laporan.html",
        {
            "user": user,
            "active_nav": "laporan",
            "items": items,
            "status_filter": status_filter,
            "tgl_dari": tgl_dari,
            "tgl_sampai": tgl_sampai,
            "total_omzet": total_omzet,
            "total_netto_selesai": total_netto_selesai,
            "avg_fcr": avg_fcr,
            "max_fcr_axis": max_fcr_axis,
        },
    )


@router.get("/export-csv")
def export_csv(
    status_filter: str = "all",
    tgl_dari: str = "",
    tgl_sampai: str = "",
    user: SessionUser = Depends(require_admin),
):
    items = _build_cycle_report_rows(status_filter=status_filter, tgl_dari=tgl_dari, tgl_sampai=tgl_sampai)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID Siklus", "Kode Kolam", "Nama Kolam", "Tanggal Tebar", "Status", "Total Pakan (kg)", "Panen/Estimasi Netto (kg)", "FCR", "Pendapatan Tunai (Rp)", "Kode Nota"])
    for it in items:
        writer.writerow([
            it["id_siklus"],
            it["kode_kolam"],
            it["nama_kolam"],
            it["tanggal_tebar"],
            it["status_siklus"],
            it["pakan_kg"],
            it["netto_kg"],
            it["fcr"],
            int(it["omzet_rp"]),
            it["kode_transaksi"],
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="rekap_siklus_simba_gurame.csv"'},
    )
