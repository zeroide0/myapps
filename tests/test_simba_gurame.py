"""Automated Black-Box, Boundary, RBAC, and DB Integration Test Suite (Modul 9)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.database.connection import fetch_one, get_connection
from app.main import app

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "app" / "database" / "schema_mysql.sql"


def _reset_mysql_seed() -> None:
    sql_text = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = get_connection(database="")
    try:
        statements = []
        buf = []
        for line in sql_text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("--"):
                continue
            buf.append(line)
            if stripped.endswith(";"):
                statements.append("\n".join(buf))
                buf.clear()
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(scope="session", autouse=True)
def clean_database_session():
    _reset_mysql_seed()
    yield
    _reset_mysql_seed()


def _login_operator() -> TestClient:
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/login", data={"email": "fadli.operator@simbagurame.local", "password": "gurame2026"}, follow_redirects=False)
    assert r.status_code == 303
    return c


def _login_admin() -> TestClient:
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/login", data={"email": "slamet.pemilik@simbagurame.local", "password": "admin2026"}, follow_redirects=False)
    assert r.status_code == 303
    return c


# TS-01: Authentication
def test_tc01_login_valid_roles():
    op = _login_operator()
    assert op.get("/dashboard").status_code == 200
    adm = _login_admin()
    assert adm.get("/dashboard").status_code == 200


def test_tc02_login_wrong_password():
    c = TestClient(app)
    r = c.post("/login", data={"email": "fadli.operator@simbagurame.local", "password": "salah_password"})
    assert r.status_code == 401
    assert "salah" in r.text.lower()


def test_tc03_protected_redirect_and_logout():
    c = TestClient(app)
    assert c.get("/dashboard", follow_redirects=False).status_code == 303
    assert c.get("/pakan", follow_redirects=False).status_code == 303
    c.post("/login", data={"email": "fadli.operator@simbagurame.local", "password": "gurame2026"})
    assert c.get("/dashboard").status_code == 200
    c.post("/logout", follow_redirects=False)
    assert c.get("/dashboard", follow_redirects=False).status_code == 303


# TS-02: Master Kolam CRUD & FK Integrity
def test_tc04_kolam_crud_cycle():
    c = _login_admin()
    r_add = c.post(
        "/kolam/create",
        data={"kode_kolam": "KLM-T99", "nama_kolam": "Kolam Uji QA", "jenis_konstruksi": "Terpal", "luas_m2": 32, "kapasitas_ekor": 1500},
        follow_redirects=False,
    )
    assert r_add.status_code == 303
    row = fetch_one("SELECT * FROM kolam WHERE kode_kolam = 'KLM-T99'")
    assert row is not None and row["kapasitas_ekor"] == 1500

    r_upd = c.post(
        f"/kolam/{row['id_kolam']}/update",
        data={"kode_kolam": "KLM-T99", "nama_kolam": "Kolam Uji QA Edit", "jenis_konstruksi": "Beton", "luas_m2": 36, "kapasitas_ekor": 1600, "status_aktif": 1},
        follow_redirects=False,
    )
    assert r_upd.status_code == 303
    row2 = fetch_one("SELECT * FROM kolam WHERE id_kolam = %s", (row["id_kolam"],))
    assert row2["nama_kolam"] == "Kolam Uji QA Edit"

    r_del = c.post(f"/kolam/{row['id_kolam']}/delete", follow_redirects=False)
    assert r_del.status_code == 303
    assert fetch_one("SELECT * FROM kolam WHERE id_kolam = %s", (row["id_kolam"],)) is None


def test_tc05_kolam_delete_fk_rejected():
    c = _login_admin()
    r = c.post("/kolam/1/delete")
    assert r.status_code == 400
    assert "Foreign Key" in r.text


def test_tc06_kolam_negative_values_rejected():
    c = _login_admin()
    r = c.post("/kolam/create", data={"kode_kolam": "KLM-BAD", "nama_kolam": "Bad", "jenis_konstruksi": "Terpal", "luas_m2": 0, "kapasitas_ekor": -10})
    assert r.status_code == 400


# TS-03: Siklus Tebar BR-01
def test_tc07_siklus_boundary_below_5cm_rejected():
    c = _login_operator()
    r = c.post("/siklus/create", data={"id_kolam": 1, "tanggal_tebar": "2026-12-02", "jumlah_tebar_awal": 1500, "ukuran_awal_cm": 4.9, "bobot_rata_awal_gram": 10})
    assert r.status_code == 400
    assert "BR-01" in r.text


def test_tc08_siklus_boundary_5cm_accepted():
    c = _login_operator()
    c.post("/kolam/create", data={"kode_kolam": "KLM-QA1", "nama_kolam": "Kolam QA Tebar", "jenis_konstruksi": "Terpal", "luas_m2": 40, "kapasitas_ekor": 2000})
    pool = fetch_one("SELECT id_kolam FROM kolam WHERE kode_kolam = 'KLM-QA1'")
    r = c.post(
        "/siklus/create",
        data={"id_kolam": pool["id_kolam"], "tanggal_tebar": "2026-12-02", "jumlah_tebar_awal": 1400, "ukuran_awal_cm": 5.0, "bobot_rata_awal_gram": 11},
        follow_redirects=False,
    )
    assert r.status_code == 303
    cyc = fetch_one("SELECT * FROM siklus_budidaya WHERE id_kolam = %s", (pool["id_kolam"],))
    assert cyc is not None and cyc["populasi_saat_ini"] == 1400


def test_tc09_siklus_double_stock_active_pond_rejected():
    c = _login_operator()
    r = c.post("/siklus/create", data={"id_kolam": 2, "tanggal_tebar": "2026-12-02", "jumlah_tebar_awal": 1500, "ukuran_awal_cm": 7.5, "bobot_rata_awal_gram": 12})
    assert r.status_code == 400
    assert "aktif" in r.text.lower()


# TS-04: Log Pakan & Dosis 3% (BR-02, NFR-05)
def test_tc10_feed_zero_and_negative_rejected():
    c = _login_operator()
    for bad in (0, -2.5):
        r = c.post("/pakan/create", data={"id_siklus": 3, "id_pakan": 4, "tanggal_pakan": "2026-12-02", "waktu_pemberian": "Pagi", "berat_pakan_kg": bad})
        assert r.status_code == 400


def test_tc11_feed_overfeeding_warning_and_confirm():
    c = _login_operator()
    r_warn = c.post("/pakan/create", data={"id_siklus": 3, "id_pakan": 4, "tanggal_pakan": "2026-12-02", "waktu_pemberian": "Gabungan", "berat_pakan_kg": 40.0})
    assert r_warn.status_code == 400
    assert "Overfeeding" in r_warn.text

    r_ok = c.post(
        "/pakan/create",
        data={"id_siklus": 3, "id_pakan": 4, "tanggal_pakan": "2026-12-02", "waktu_pemberian": "Gabungan", "berat_pakan_kg": 40.0, "konfirmasi_overfeeding": "1"},
        follow_redirects=False,
    )
    assert r_ok.status_code == 303


def test_tc12_feed_normal_persisted():
    c = _login_operator()
    before = fetch_one("SELECT COUNT(*) AS cnt FROM log_pakan_harian WHERE id_siklus = 3")["cnt"]
    r = c.post(
        "/pakan/create",
        data={"id_siklus": 3, "id_pakan": 4, "tanggal_pakan": "2026-12-02", "waktu_pemberian": "Gabungan", "berat_pakan_kg": 23.18},
        follow_redirects=False,
    )
    assert r.status_code == 303
    after = fetch_one("SELECT COUNT(*) AS cnt FROM log_pakan_harian WHERE id_siklus = 3")["cnt"]
    assert after == before + 1


# TS-05: Monitoring (BR-03, BR-04, UC-13)
def test_tc13_mortality_overflow_rejected():
    c = _login_operator()
    pop_before = fetch_one("SELECT populasi_saat_ini FROM siklus_budidaya WHERE id_siklus = 3")["populasi_saat_ini"]
    r = c.post(
        "/monitoring/mortalitas",
        data={"id_siklus": 3, "tanggal_kejadian": "2026-12-02", "jumlah_mati": pop_before + 1, "dugaan_penyebab": "Test", "tindakan_penanganan": "Test"},
    )
    assert r.status_code == 400
    assert "BR-04" in r.text
    assert fetch_one("SELECT populasi_saat_ini FROM siklus_budidaya WHERE id_siklus = 3")["populasi_saat_ini"] == pop_before


def test_tc14_mortality_deduction_and_sampling_update():
    c = _login_operator()
    pop_before = fetch_one("SELECT populasi_saat_ini FROM siklus_budidaya WHERE id_siklus = 5")["populasi_saat_ini"]
    r_m = c.post(
        "/monitoring/mortalitas",
        data={"id_siklus": 5, "tanggal_kejadian": "2026-12-02", "jumlah_mati": 10, "dugaan_penyebab": "Hujan", "tindakan_penanganan": "Garam"},
        follow_redirects=False,
    )
    assert r_m.status_code == 303
    assert fetch_one("SELECT populasi_saat_ini FROM siklus_budidaya WHERE id_siklus = 5")["populasi_saat_ini"] == pop_before - 10

    r_s = c.post(
        "/monitoring/sampling",
        data={"id_siklus": 5, "tanggal_sampling": "2026-12-02", "bobot_rata_gram": 200, "panjang_rata_cm": 17.5, "catatan": "Sampling QA"},
        follow_redirects=False,
    )
    assert r_s.status_code == 303


def test_tc15_water_circulation_clears_alert():
    from datetime import date
    c = _login_operator()
    assert "Amonia Pekat" in c.get("/dashboard").text
    r = c.post(
        "/monitoring/air",
        data={"id_siklus": 4, "tanggal_cek": date.today().isoformat(), "warna_air": "Hijau Cerah", "bau_amonia": "Normal", "status_sirkulasi_air": 1, "catatan": "Kuras QA"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    assert "Peringatan Sanitasi" not in c.get("/dashboard").text


# TS-06: Multi-Keranjang Panen & Auto FCR (BR-05..07)
def test_tc16_panen_tara_gte_bruto_rejected():
    adm = _login_admin()
    before_panen = fetch_one("SELECT COUNT(*) AS c FROM penjualan_panen")["c"]
    r = adm.post(
        "/panen/create",
        data={"id_siklus": 4, "id_tengkulak": 1, "tanggal_panen": "2026-12-02", "harga_per_kg": 32000, "bruto": [120.0, 15.0], "tara": [10.0, 15.0]},
    )
    assert r.status_code == 400
    assert "BR-05" in r.text
    assert fetch_one("SELECT COUNT(*) AS c FROM penjualan_panen")["c"] == before_panen


def test_tc17_panen_multikeranjang_atomic_and_fcr_reconciled():
    adm = _login_admin()
    r = adm.post(
        "/panen/create",
        data={
            "id_siklus": 4,
            "id_tengkulak": 1,
            "tanggal_panen": "2026-12-02",
            "harga_per_kg": 32000,
            "bruto": [520.0, 530.0, 540.0],
            "tara": [15.0, 15.0, 15.0],
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    panen = fetch_one("SELECT * FROM penjualan_panen WHERE id_siklus = 4")
    assert panen is not None
    assert float(panen["total_netto_kg"]) == 1545.0
    assert panen["metode_bayar"] == "Tunai" and panen["status_bayar"] == "Lunas"
    details_cnt = fetch_one("SELECT COUNT(*) AS c FROM detail_timbangan_panen WHERE id_panen = %s", (panen["id_panen"],))["c"]
    assert details_cnt == 3
    eval_row = fetch_one("SELECT * FROM evaluasi_siklus_fcr WHERE id_siklus = 4")
    assert eval_row is not None and float(eval_row["fcr_akhir"]) > 0
    assert fetch_one("SELECT status_siklus FROM siklus_budidaya WHERE id_siklus = 4")["status_siklus"] == "Selesai"
    assert panen["kode_transaksi"] in adm.get("/laporan/export-csv").text


# TS-07: RBAC & Security
def test_tc18_rbac_operator_blocked_403():
    op = _login_operator()
    for path in ("/panen", "/tengkulak", "/laporan", "/laporan/export-csv", "/pengguna"):
        res = op.get(path)
        assert res.status_code == 403, f"Expected 403 for operator on {path}"


def test_tc19_sql_injection_and_sort_whitelist_safe():
    adm = _login_admin()
    r = adm.get("/kolam", params={"q": "' OR '1'='1", "sort_by": "id_kolam; DROP TABLE kolam"})
    assert r.status_code == 200
    assert fetch_one("SELECT COUNT(*) AS c FROM kolam")["c"] >= 5


# TS-08: Adversarial Boundary & Bug Discovery
def test_tc20_bug01_monitoring_rejects_closed_cycle():
    c = _login_operator()
    # Siklus #1 has status_siklus='Selesai'
    r_samp = c.post(
        "/monitoring/sampling",
        data={"id_siklus": 1, "tanggal_sampling": "2026-12-02", "bobot_rata_gram": 900, "panjang_rata_cm": 30, "catatan": "Illegal on closed cycle"},
    )
    assert r_samp.status_code == 400
    r_air = c.post(
        "/monitoring/air",
        data={"id_siklus": 1, "tanggal_cek": "2026-12-02", "warna_air": "Keruh", "bau_amonia": "Normal", "status_sirkulasi_air": 0, "catatan": "Illegal"},
    )
    assert r_air.status_code == 400


def test_tc21_bug02_tengkulak_update_blank_rejected():
    adm = _login_admin()
    r = adm.post("/tengkulak/1/update", data={"nama_tengkulak": "   ", "no_hp": "   ", "wilayah_asal": "   "})
    assert r.status_code == 400
    row = fetch_one("SELECT nama_tengkulak FROM tengkulak WHERE id_tengkulak = 1")
    assert row["nama_tengkulak"].strip() != ""


def test_tc22_bug03_kolam_update_invalid_enum_handled_400():
    adm = _login_admin()
    r = adm.post(
        "/kolam/1/update",
        data={"kode_kolam": "KLM-A1", "nama_kolam": "Kolam Terpal A1", "jenis_konstruksi": "PlastikInvalid", "luas_m2": 40, "kapasitas_ekor": 2000, "status_aktif": 1},
    )
    assert r.status_code == 400
