"""Pure aquaculture domain formulas (BR-01..BR-07) and shared cycle KPI queries."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.database.connection import fetch_all


def calc_biomassa_kg(populasi_ekor: int, bobot_rata_gram: float) -> float:
    return round((max(0, int(populasi_ekor)) * max(0.0, float(bobot_rata_gram))) / 1000.0, 2)


def calc_dosis_3_4(biomassa_kg: float) -> tuple[float, float]:
    bio = max(0.0, float(biomassa_kg))
    return round(bio * 0.03, 2), round(bio * 0.04, 2)


def check_sanitation_alert(days_since_check: int | None, bau_amonia: str | None) -> tuple[bool, str]:
    if bau_amonia == "Pekat":
        return True, f"Amonia Pekat ({days_since_check if days_since_check is not None else '?'}h)"
    if days_since_check is None or days_since_check > 21:
        label = f"Belum cek >21h ({days_since_check}h)" if days_since_check is not None else "Belum pernah cek air"
        return True, label
    return False, f"Normal ({days_since_check}h)"


def calc_netto_weights(
    rows: list[tuple[float, float]],
) -> tuple[float, float, float, list[dict[str, float | int]]]:
    if not rows:
        raise ValueError("Minimal satu keranjang timbangan panen wajib diisi.")
    details: list[dict[str, float | int]] = []
    sum_bruto = 0.0
    sum_tara = 0.0
    for idx, (bruto_raw, tara_raw) in enumerate(rows, start=1):
        bruto = float(bruto_raw)
        tara = float(tara_raw)
        if bruto <= 0 or tara < 0 or bruto <= tara:
            raise ValueError(
                f"Validasi BR-05 gagal pada Keranjang #{idx}: Berat Bruto ({bruto} kg) harus lebih besar dari Tara ({tara} kg)."
            )
        netto = round(bruto - tara, 2)
        sum_bruto += bruto
        sum_tara += tara
        details.append({"no": idx, "bruto": round(bruto, 2), "tara": round(tara, 2), "netto": netto})
    sum_bruto = round(sum_bruto, 2)
    sum_tara = round(sum_tara, 2)
    sum_netto = round(sum_bruto - sum_tara, 2)
    return sum_bruto, sum_tara, sum_netto, details


def calc_fcr(total_pakan_kg: float, panen_netto_kg: float, bobot_benih_awal_kg: float) -> float:
    gain = float(panen_netto_kg) - float(bobot_benih_awal_kg)
    if gain <= 0:
        raise ValueError("Selisih bobot panen netto terhadap bobot benih awal harus > 0 kg untuk menghitung FCR.")
    return round(float(total_pakan_kg) / gain, 2)


def fetch_active_cycle_summaries() -> list[dict[str, Any]]:
    rows = fetch_all(
        """
        SELECT
            s.id_siklus,
            s.id_kolam,
            s.tanggal_tebar,
            s.jumlah_tebar_awal,
            s.populasi_saat_ini,
            s.bobot_rata_awal_gram,
            k.kode_kolam,
            k.nama_kolam,
            k.jenis_konstruksi,
            COALESCE(
                (SELECT sb.bobot_rata_gram
                 FROM sampling_bobot sb
                 WHERE sb.id_siklus = s.id_siklus
                 ORDER BY sb.tanggal_sampling DESC, sb.id_sampling DESC
                 LIMIT 1),
                s.bobot_rata_awal_gram
            ) AS bobot_terakhir_gram,
            (SELECT ka.tanggal_cek
             FROM log_kualitas_air ka
             WHERE ka.id_siklus = s.id_siklus
             ORDER BY ka.tanggal_cek DESC, ka.id_kualitas_air DESC
             LIMIT 1) AS tgl_air_terakhir,
            (SELECT ka.bau_amonia
             FROM log_kualitas_air ka
             WHERE ka.id_siklus = s.id_siklus
             ORDER BY ka.tanggal_cek DESC, ka.id_kualitas_air DESC
             LIMIT 1) AS bau_amonia_terakhir,
            COALESCE(
                (SELECT SUM(lp.berat_pakan_kg)
                 FROM log_pakan_harian lp
                 WHERE lp.id_siklus = s.id_siklus),
                0
            ) AS total_pakan_kg
        FROM siklus_budidaya s
        JOIN kolam k ON k.id_kolam = s.id_kolam
        WHERE s.status_siklus = 'Aktif'
        ORDER BY s.id_siklus ASC
        """
    )
    today = date.today()
    enriched: list[dict[str, Any]] = []
    for r in rows:
        pop = int(r["populasi_saat_ini"])
        bobot_g = float(r["bobot_terakhir_gram"])
        bio = calc_biomassa_kg(pop, bobot_g)
        d3, d4 = calc_dosis_3_4(bio)
        tgl_air = r["tgl_air_terakhir"] or r["tanggal_tebar"]
        days_since = (today - tgl_air).days if tgl_air else None
        is_alert, air_label = check_sanitation_alert(days_since, r["bau_amonia_terakhir"])
        enriched.append(
            {
                **r,
                "populasi_saat_ini": pop,
                "bobot_terakhir_gram": bobot_g,
                "biomassa_kg": bio,
                "dosis_3_kg": d3,
                "dosis_4_kg": d4,
                "days_since_air": days_since,
                "sanitation_alert": is_alert,
                "sanitation_label": air_label,
                "siap_panen": bobot_g >= 500.0,
                "bobot_benih_awal_kg": round((int(r["jumlah_tebar_awal"]) * float(r["bobot_rata_awal_gram"])) / 1000.0, 2),
                "total_pakan_kg": float(r["total_pakan_kg"]),
            }
        )
    return enriched
