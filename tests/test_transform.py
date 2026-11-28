import json
from datetime import date
from pathlib import Path

import pytest

from radar.extract import iter_months, month_bounds, write_atomic
from radar.transform import build, gabung, parse_price, rows_from_payload

PAYLOAD = {
    "province_id": 13,
    "province_name": "DKI Jakarta",
    "data": [
        {"no": "I", "name": "Cabai Merah", "level": 1, "03/11/2026": "45,000", "04/11/2026": "46,250"},
        {"no": 1, "name": "Cabai Merah Keriting ", "level": 2, "03/11/2026": "44,000", "04/11/2026": "-"},
        {"no": "II", "name": "Gula Pasir", "level": 1, "03/11/2026": "20,050", "04/11/2026": ""},
        {"no": 1, "name": "Gula Pasir Lokal", "level": 2, "03/11/2026": "19,700", "04/11/2026": None},
    ],
}


@pytest.mark.parametrize(
    "raw,expected",
    [("16,500", 16500), ("1,250,000", 1250000), ("-", None), ("", None), (None, None), (17000, 17000)],
)
def test_parse_price(raw, expected):
    assert parse_price(raw) == expected


def test_wide_to_long_shape_and_cleaning():
    rows = rows_from_payload(PAYLOAD)
    assert len(rows) == 8  # 4 baris x 2 tanggal
    keriting = [r for r in rows if r["komoditas"] == "Cabai Merah Keriting"]
    assert len(keriting) == 2, "spasi di akhir nama harus dibuang"
    assert all(r["kategori"] == "Cabai Merah" for r in keriting)
    assert keriting[1]["harga"] is None, "'-' harus jadi NULL, bukan 0"


def test_subkomoditas_ikut_kategori_terakhir():
    rows = rows_from_payload(PAYLOAD)
    lokal = next(r for r in rows if r["komoditas"] == "Gula Pasir Lokal")
    assert lokal["kategori"] == "Gula Pasir" and not lokal["is_kategori"]


def test_build_types(tmp_path: Path):
    d = tmp_path / "prov=13"
    d.mkdir()
    (d / "2026-11.json").write_text(json.dumps(PAYLOAD), "utf-8")
    df = build(tmp_path)
    assert len(df) == 8
    assert str(df["harga"].dtype) == "Int64"


def test_build_dedup_file_terakhir_menang(tmp_path: Path):
    """Dua file yang sama-sama memuat 03/11/2026 untuk komoditas yang sama:
    hasil harus satu baris, dengan nilai dari file yang diproses terakhir."""
    d = tmp_path / "prov=13"
    d.mkdir()
    lama = {**PAYLOAD, "data": [{"name": "Gula Pasir Lokal", "level": 2, "03/11/2026": "19,000"}]}
    baru = {**PAYLOAD, "data": [{"name": "Gula Pasir Lokal", "level": 2, "03/11/2026": "19,700"}]}
    (d / "2026-10.json").write_text(json.dumps(lama), "utf-8")
    (d / "2026-11.json").write_text(json.dumps(baru), "utf-8")
    df = build(tmp_path)
    assert len(df) == 1
    assert df.loc[0, "harga"] == 19700


def test_write_atomic_tidak_meninggalkan_file_sementara(tmp_path: Path):
    target = tmp_path / "prov=13" / "2026-11.json"
    write_atomic(target, '{"a": 1}')
    write_atomic(target, '{"a": 2}')  # timpa
    assert json.loads(target.read_text("utf-8")) == {"a": 2}
    assert [p.name for p in target.parent.iterdir()] == ["2026-11.json"]


def test_iter_months_lintas_tahun():
    assert list(iter_months("2025-11", "2026-02")) == [(2025, 11), (2025, 12), (2026, 1), (2026, 2)]


def test_month_bounds_bulan_berjalan_dipotong_hari_ini():
    assert month_bounds(2026, 11, today=date(2026, 11, 11)) == ("2026-11-01", "2026-11-11")
    assert month_bounds(2024, 2, today=date(2026, 11, 11)) == ("2024-02-01", "2024-02-29")


def test_gabung_baris_baru_menimpa_dan_baris_lama_tetap():
    import pandas as pd

    def baris(tgl, harga):
        return {"tanggal": pd.Timestamp(tgl), "province_id": 13, "provinsi": "DKI Jakarta", "kategori": "Beras",
                "komoditas": "Beras Medium I", "is_kategori": False, "harga": harga}

    lama = pd.DataFrame([baris("2026-10-01", 14000), baris("2026-11-03", 15000)])
    baru = pd.DataFrame([baris("2026-11-03", 15100), baris("2026-11-04", 15200)])  # 3 Nov direvisi PIHPS
    df = gabung(lama, baru)
    assert df["tanggal"].dt.strftime("%m-%d").tolist() == ["10-01", "11-03", "11-04"]
    assert df["harga"].tolist() == [14000, 15100, 15200]
