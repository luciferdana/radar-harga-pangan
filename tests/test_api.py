"""Tes backend FastAPI terhadap gudang data (data/radar.duckdb, atau RADAR_DB).

Dilewati jika gudang belum dibangun. Di CI gudang dibangun dari sampel 2 bulan, jadi tes memeriksa bentuk
respons dan aturan validasi, bukan angka tertentu.
"""

import pytest

from radar import kueri

pytestmark = pytest.mark.skipif(not kueri.DB_PATH.exists(), reason="gudang data belum dibangun (jalankan dbt build)")


@pytest.fixture(scope="module")
def klien():
    from fastapi.testclient import TestClient

    from radar.api.app import app

    return TestClient(app)


@pytest.fixture(scope="module")
def satu_komoditas(klien):
    return klien.get("/api/komoditas").json()[0]["komoditas"]


def test_meta(klien):
    r = klien.get("/api/meta")
    assert r.status_code == 200
    m = r.json()
    assert m["jumlah_provinsi"] == 34 and m["tanggal_awal"] <= m["tanggal_akhir"]


def test_papan_berisi_semua_komoditas_dan_boleh_di_cache(klien):
    r = klien.get("/api/komoditas")
    assert r.status_code == 200
    assert len(r.json()) == klien.get("/api/meta").json()["jumlah_komoditas"]
    assert "s-maxage" in r.headers["cache-control"]


def test_tren_mingguan_urut_dan_rentang_masuk_akal(klien, satu_komoditas):
    data = klien.get(f"/api/komoditas/{satu_komoditas}/tren").json()
    assert data and [d["minggu"] for d in data] == sorted(d["minggu"] for d in data)
    assert all(d["termurah"] <= d["rata2"] <= d["termahal"] for d in data)


def test_provinsi(klien, satu_komoditas):
    data = klien.get(f"/api/komoditas/{satu_komoditas}/provinsi").json()
    assert 0 < len(data) <= 34
    assert [d["harga"] for d in data] == sorted((d["harga"] for d in data), reverse=True)


def test_komoditas_tidak_dikenal_404(klien):
    assert klien.get("/api/komoditas/Bensin Pertalite/tren").status_code == 404
    assert klien.get("/api/lonjakan", params={"komoditas": "Emas"}).status_code == 404


@pytest.mark.parametrize("url", ["/api/lonjakan?hari=0", "/api/lonjakan?hari=999", "/api/komoditas/x/tren?tahun=-1"])
def test_parameter_di_luar_batas_422(klien, url):
    assert klien.get(url).status_code in (404, 422)


def test_input_jahat_diperlakukan_sebagai_teks(klien):
    # Nama komoditas dikirim sebagai parameter query, bukan disambung ke SQL.
    r = klien.get("/api/lonjakan", params={"komoditas": "x' or '1'='1"})
    assert r.status_code == 404


def test_lonjakan_dan_idul_fitri(klien):
    assert klien.get("/api/lonjakan", params={"hari": 60}).status_code == 200
    data = klien.get("/api/idul-fitri").json()
    assert all({"tahun", "kategori", "naik_pct"} <= d.keys() for d in data)
