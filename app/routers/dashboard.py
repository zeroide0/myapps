"""Dashboard Operational router (UC-09 & Sanitation/Harvest Alerts)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.auth import SessionUser, require_user
from app.database.connection import fetch_all
from app.services.aquaculture import fetch_active_cycle_summaries

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter()


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request, user: SessionUser = Depends(require_user)):
    cycles = fetch_active_cycle_summaries()
    total_pop = sum(c["populasi_saat_ini"] for c in cycles)
    total_bio = round(sum(c["biomassa_kg"] for c in cycles), 1)
    total_dosis = round(sum(c["dosis_3_kg"] for c in cycles), 2)
    ready_count = sum(1 for c in cycles if c["siap_panen"])

    sanitation_alerts = [c for c in cycles if c["sanitation_alert"]]
    harvest_ready = [c for c in cycles if c["siap_panen"]]

    recent_feeds = fetch_all(
        """
        SELECT lp.tanggal_pakan, lp.berat_pakan_kg, k.nama_kolam, jp.kode_pakan
        FROM log_pakan_harian lp
        JOIN siklus_budidaya s ON s.id_siklus = lp.id_siklus
        JOIN kolam k ON k.id_kolam = s.id_kolam
        JOIN jenis_pakan jp ON jp.id_pakan = lp.id_pakan
        ORDER BY lp.tanggal_pakan DESC, lp.id_log_pakan DESC
        LIMIT 4
        """
    )

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": user,
            "active_nav": "dashboard",
            "cycles": cycles,
            "total_pop": total_pop,
            "total_bio": total_bio,
            "total_dosis": total_dosis,
            "ready_count": ready_count,
            "sanitation_alerts": sanitation_alerts,
            "harvest_ready": harvest_ready,
            "recent_feeds": recent_feeds,
        },
    )
