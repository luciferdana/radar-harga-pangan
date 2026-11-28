"""Query untuk API dashboard. Semua angka dihitung di sini dengan SQL; frontend hanya menampilkan.

Modul ini sengaja hanya bergantung pada duckdb (tanpa pandas atau dbt), supaya backend yang di-deploy
ke Vercel tetap kecil. Nama komoditas dan parameter lain selalu dikirim sebagai parameter query (?),
tidak pernah disambung ke teks SQL.
"""

from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path

import duckdb

DB_PATH = Path(os.environ.get("RADAR_DB", Path(__file__).resolve().parents[2] / "data" / "radar.duckdb"))


def koneksi(path: Path = DB_PATH) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path), read_only=True, config={"enable_external_access": False})


def _baris(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> list[dict]:
    cur = con.execute(sql, params or [])
    kolom = [d[0] for d in cur.description]
    return [{k: _bersih(v) for k, v in zip(kolom, r)} for r in cur.fetchall()]


def _bersih(v):
    if isinstance(v, (date, datetime)):
        return v.isoformat()[:10]
    if isinstance(v, float):
        return round(v, 2)
    return v


def _persen(kini, lalu):
    return None if kini is None or not lalu else round(100 * (kini / lalu - 1), 1)


def meta(con) -> dict:
    awal, akhir = con.execute("select min(tanggal), max(tanggal) from mart_harga_nasional").fetchone()
    return {
        "tanggal_awal": _bersih(awal),
        "tanggal_akhir": _bersih(akhir),
        "jumlah_provinsi": con.execute("select count(*) from dim_provinsi").fetchone()[0],
        "jumlah_komoditas": con.execute("select count(*) from dim_komoditas").fetchone()[0],
        "jumlah_baris": con.execute("select count(*) from fct_harga_harian").fetchone()[0],
    }


def daftar_komoditas(con) -> set[str]:
    return {r[0] for r in con.execute("select komoditas from dim_komoditas").fetchall()}


# Harga terakhir per komoditas beserta perubahan terhadap 7, 30, dan 365 hari sebelumnya.
# ASOF JOIN mengambil tanggal terdekat yang <= tanggal patokan, karena PIHPS tidak melapor di akhir pekan dan libur.
_SQL_PAPAN = """
with kini as (
    select * from mart_harga_nasional where tanggal = (select max(tanggal) from mart_harga_nasional)
),
patokan as (
    select k.komoditas, h.hari, k.tanggal - h.hari * interval 1 day as tanggal
    from kini k cross join (values (7), (30), (365)) h(hari)
),
lalu as (
    select p.komoditas, p.hari, n.harga_rata2
    from patokan p asof join mart_harga_nasional n
      on p.komoditas = n.komoditas and p.tanggal >= n.tanggal
),
spark as (
    select komoditas, list(harga_rata2 order by tanggal) as spark
    from mart_harga_nasional
    where tanggal > (select max(tanggal) from mart_harga_nasional) - interval 90 days
    group by komoditas
)
select
    k.komoditas, k.kategori, k.satuan, k.tanggal, k.harga_rata2 as harga, k.jumlah_provinsi_lapor as n_lapor,
    k.harga_termurah, k.provinsi_termurah, k.harga_termahal, k.provinsi_termahal, k.rasio_termahal_termurah as rasio,
    max(case when l.hari = 7 then l.harga_rata2 end)   as harga_7,
    max(case when l.hari = 30 then l.harga_rata2 end)  as harga_30,
    max(case when l.hari = 365 then l.harga_rata2 end) as harga_365,
    any_value(s.spark) as spark
from kini k
left join lalu l using (komoditas)
left join spark s using (komoditas)
group by all
order by k.kategori, k.komoditas
"""


def papan(con) -> list[dict]:
    hasil = _baris(con, _SQL_PAPAN)
    for r in hasil:
        r["ubah_7"] = _persen(r["harga"], r.pop("harga_7"))
        r["ubah_30"] = _persen(r["harga"], r.pop("harga_30"))
        r["ubah_365"] = _persen(r["harga"], r.pop("harga_365"))
    return hasil


# Seri mingguan: rata-rata nasional dan rentang provinsi termurah-termahal (rata-rata harian dalam seminggu).
_SQL_TREN = """
select date_trunc('week', tanggal) as minggu,
       round(avg(harga_rata2)) as rata2, round(avg(harga_termurah)) as termurah, round(avg(harga_termahal)) as termahal
from mart_harga_nasional
where komoditas = ?
  and (? = 0 or tanggal > (select max(tanggal) from mart_harga_nasional) - ? * interval 1 year)
group by all
order by minggu
"""


def tren(con, komoditas: str, tahun: int = 0) -> list[dict]:
    return _baris(con, _SQL_TREN, [komoditas, tahun, tahun])


# Harga terakhir tiap provinsi (laporan tidak kosong dalam 14 hari terakhir) dan perubahan 30 hari.
_SQL_PROVINSI = """
with t as (select max(tanggal) as t from fct_harga_harian where harga is not null),
lapor as (
    select p.provinsi, p.wilayah, f.tanggal, f.harga
    from fct_harga_harian f
    join dim_provinsi p using (province_id) join dim_komoditas k using (komoditas_key)
    where f.harga is not null and k.komoditas = ?
),
kini as (
    select provinsi, wilayah, max(tanggal) as tanggal, arg_max(harga, tanggal) as harga
    from lapor, t where tanggal > t.t - interval 14 days
    group by all
),
lalu as (
    select provinsi, arg_max(harga, tanggal) as harga_30
    from lapor, t where tanggal <= t.t - interval 30 days and tanggal > t.t - interval 60 days
    group by all
)
select kini.*, lalu.harga_30
from kini left join lalu using (provinsi)
order by harga desc
"""


def provinsi(con, komoditas: str) -> list[dict]:
    hasil = _baris(con, _SQL_PROVINSI, [komoditas])
    for r in hasil:
        r["ubah_30"] = _persen(r["harga"], r.pop("harga_30"))
    return hasil


_SQL_LONJAKAN = """
select tanggal, provinsi, wilayah, komoditas, harga, median_28h, naik_pct
from mart_lonjakan_harga
where tanggal > (select max(tanggal) from mart_harga_nasional) - ? * interval 1 day
  and (?::varchar is null or komoditas = ?)
order by tanggal desc, naik_pct desc
"""


def lonjakan(con, hari: int = 30, komoditas: str | None = None) -> list[dict]:
    return _baris(con, _SQL_LONJAKAN, [hari, komoditas, komoditas])


# Sama dengan dbt/analyses/efek_idul_fitri.sql, tetapi per tahun supaya sebaran antartahun terlihat.
_SQL_IDUL_FITRI = """
select t.tahun, k.kategori,
       round(100 * (avg(case when t.hari_menuju_idul_fitri between 1 and 14 then f.harga end)
                  / avg(case when t.hari_menuju_idul_fitri between 45 and 90 then f.harga end) - 1), 1) as naik_pct
from fct_harga_harian f
join dim_tanggal t using (tanggal)
join dim_komoditas k using (komoditas_key)
group by all
having naik_pct is not null
order by k.kategori, t.tahun
"""


def idul_fitri(con) -> list[dict]:
    return _baris(con, _SQL_IDUL_FITRI)
