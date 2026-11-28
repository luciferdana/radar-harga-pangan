"""Set evaluasi harus tetap valid terhadap skema gudang data.

Jika kolom atau tabel di dbt diganti nama, SQL acuan di eval/*.yml ikut rusak dan skor evaluasi jadi tidak berarti.
Tes ini menjalankan setiap SQL acuan dan memeriksanya dengan penjaga yang sama yang dipakai untuk jawaban model.
Butuh gudang data (data/radar.duckdb); dilewati jika belum dibangun. Di CI gudang dibangun dari sampel 2 bulan,
jadi yang diperiksa adalah skema dan nama, bukan angkanya.
"""

from pathlib import Path

import pytest
import yaml

from radar.llm.db import DB_PATH, jalankan, koneksi, nilai_entitas, periksa_cakupan, periksa_entitas

KASUS = [
    pytest.param(k, id=k["id"])
    for f in sorted(Path("eval").glob("tanya_data*.yml"))
    for k in yaml.safe_load(f.read_text(encoding="utf-8"))
]

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="gudang data belum dibangun (jalankan dbt build)")


@pytest.fixture(scope="module")
def gudang():
    with koneksi() as con:
        yield con, nilai_entitas(con)


def test_ada_tiga_set_evaluasi():
    assert len(KASUS) == 32


@pytest.mark.parametrize("kasus", KASUS)
def test_sql_acuan_jalan_dan_lolos_penjaga(gudang, kasus):
    con, sah = gudang
    periksa_entitas(kasus["sql"], sah)
    periksa_cakupan(kasus["pertanyaan"], kasus["sql"], sah)
    jalankan(con, kasus["sql"])
