"""Laporan mingguan otomatis.

Pembagian kerja:
  - SQL menghitung semua angka (perubahan harga minggu ini vs minggu lalu, lonjakan, ketimpangan).
  - Model hanya menulis narasi dari daftar fakta yang sudah jadi.
  - cek_angka() memastikan setiap angka di narasi memang ada di daftar fakta. Angka yang tidak
    ditemukan ditandai di laporan, karena model bahasa bisa "mengarang" angka yang terdengar wajar.

    python -m radar.llm.laporan            # minggu yang berakhir di tanggal data terakhir
    python -m radar.llm.laporan 2026-10-31 # minggu yang berakhir di tanggal tertentu
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import duckdb
import pandas as pd

from radar.llm import ollama
from radar.llm.db import koneksi

OUT_DIR = Path("laporan")
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


def rupiah(x: float) -> str:
    return "Rp" + f"{round(x):,}".replace(",", ".")


def persen(x: float) -> str:
    return f"{x:+.1f}%".replace(".", ",")


def tgl(d: date) -> str:
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


@dataclass
class Fakta:
    akhir: date
    perubahan: pd.DataFrame
    lonjakan_per_komoditas: pd.DataFrame
    lonjakan_terbesar: pd.DataFrame
    ketimpangan: pd.DataFrame

    @property
    def awal(self) -> date:
        return self.akhir - timedelta(days=6)


def hitung_fakta(con: duckdb.DuckDBPyConnection, akhir: date | None = None) -> Fakta:
    if akhir is None:
        akhir = con.sql("select max(tanggal) from mart_harga_nasional").fetchall()[0][0]
    a = akhir.isoformat()
    minggu = f"""
        case when tanggal between date '{a}' - 6 and date '{a}' then 'ini'
             when tanggal between date '{a}' - 13 and date '{a}' - 7 then 'lalu' end"""

    perubahan = con.sql(f"""
        with per_minggu as (
            select komoditas, {minggu} as minggu, avg(harga_rata2) as harga
            from mart_harga_nasional
            where tanggal between date '{a}' - 13 and date '{a}'
            group by all
        )
        select komoditas,
               max(harga) filter (minggu = 'lalu') as minggu_lalu,
               max(harga) filter (minggu = 'ini')  as minggu_ini,
               100 * (minggu_ini / minggu_lalu - 1) as ubah_pct
        from per_minggu group by komoditas
        having minggu_lalu is not null and minggu_ini is not null
        order by ubah_pct desc
    """).df()

    lonjakan = f"from mart_lonjakan_harga where tanggal between date '{a}' - 6 and date '{a}'"
    lonjakan_per_komoditas = con.sql(f"""
        select komoditas, count(*) as kejadian, count(distinct provinsi) as provinsi
        {lonjakan} group by komoditas order by kejadian desc, komoditas limit 5
    """).df()
    lonjakan_terbesar = con.sql(f"""
        select provinsi, komoditas, max(naik_pct) as naik_pct
        {lonjakan} group by provinsi, komoditas order by naik_pct desc limit 5
    """).df()

    ketimpangan = con.sql(f"""
        select komoditas, avg(rasio_termahal_termurah) as rasio
        from mart_harga_nasional where tanggal between date '{a}' - 6 and date '{a}'
        group by komoditas order by rasio desc limit 3
    """).df()

    return Fakta(akhir, perubahan, lonjakan_per_komoditas, lonjakan_terbesar, ketimpangan)


def daftar_fakta(f: Fakta) -> str:
    """Fakta dalam bentuk teks yang sudah diformat. Model hanya boleh memakai angka dari sini."""
    baris = [f"Periode: {tgl(f.awal)} sampai {tgl(f.akhir)}, dibandingkan dengan 7 hari sebelumnya."]

    def ubah(r) -> str:
        return f"- {r.komoditas}: {rupiah(r.minggu_lalu)} -> {rupiah(r.minggu_ini)} ({persen(r.ubah_pct)})"

    naik = f.perubahan[f.perubahan.ubah_pct > 0].head(5)
    turun = f.perubahan[f.perubahan.ubah_pct < 0].sort_values("ubah_pct").head(5)
    baris.append("\nKenaikan harga rata-rata nasional terbesar:")
    baris += [ubah(r) for r in naik.itertuples()] or ["- tidak ada"]
    baris.append("\nPenurunan harga rata-rata nasional terbesar:")
    baris += [ubah(r) for r in turun.itertuples()] or ["- tidak ada"]

    baris.append("\nLonjakan harga di provinsi (harga >= 25% di atas median 28 hari), menurut komoditas:")
    baris += [
        f"- {r.komoditas}: {r.kejadian} kejadian di {r.provinsi} provinsi" for r in f.lonjakan_per_komoditas.itertuples()
    ] or ["- tidak ada lonjakan"]
    baris.append("\nLonjakan terbesar:")
    baris += [
        f"- {r.komoditas} di {r.provinsi}: {persen(r.naik_pct)} di atas median" for r in f.lonjakan_terbesar.itertuples()
    ] or ["- tidak ada"]

    baris.append("\nKetimpangan antarprovinsi tertinggi (harga provinsi termahal dibagi termurah):")
    baris += [f"- {r.komoditas}: {r.rasio:.1f}x".replace(".", ",") for r in f.ketimpangan.itertuples()]
    return "\n".join(baris)


PROMPT = """Kamu analis harga pangan. Tulis laporan mingguan singkat (150-250 kata) dalam bahasa Indonesia
untuk pembaca umum, berdasarkan FAKTA di bawah.

Aturan:
- Pakai HANYA angka yang tertulis di FAKTA, dengan format yang sama persis (contoh: Rp45.250, +3,2%).
  Jangan menghitung angka baru, jangan membulatkan, jangan menebak penyebab yang tidak disebut.
- Susun dalam 3 paragraf: ringkasan umum, perubahan harga nasional, lonjakan dan ketimpangan di provinsi.
- Tanpa judul dan tanpa daftar berpoin.

FAKTA:
{fakta}"""

_ANGKA = re.compile(r"\d+(?:[.,]\d+)*")


def _normal(token: str) -> str:
    return token.rstrip(".,")


def cek_angka(narasi: str, fakta: str) -> list[str]:
    """Kembalikan angka di narasi yang tidak ada di teks fakta."""
    dikenal = {_normal(t) for t in _ANGKA.findall(fakta)}
    return sorted({_normal(t) for t in _ANGKA.findall(narasi)} - dikenal)


def tabel_md(df: pd.DataFrame) -> str:
    kolom = list(df.columns)
    baris = ["| " + " | ".join(kolom) + " |", "|" + "---|" * len(kolom)]
    baris += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(baris)


def susun_laporan(f: Fakta, narasi: str, tidak_ditemukan: list[str], model: str) -> str:
    perubahan = f.perubahan.assign(
        minggu_lalu=f.perubahan.minggu_lalu.map(rupiah),
        minggu_ini=f.perubahan.minggu_ini.map(rupiah),
        ubah_pct=f.perubahan.ubah_pct.map(persen),
    )
    cek = (
        "Semua angka di narasi cocok dengan data."
        if not tidak_ditemukan
        else "⚠️ Angka berikut ada di narasi tetapi **tidak ditemukan** di data, periksa sebelum dipakai: "
        + ", ".join(tidak_ditemukan)
    )
    return f"""# Laporan Harga Pangan Mingguan: {tgl(f.awal)} – {tgl(f.akhir)}

{narasi.strip()}

---

**Pengecekan angka:** {cek}

<sub>Narasi ditulis oleh model lokal `{model}`. Semua angka dan tabel di bawah dihitung langsung dengan SQL dari gudang data.
Sumber: PIHPS Nasional, Bank Indonesia (harga pasar tradisional).</sub>

## Lampiran: perubahan harga rata-rata nasional (7 hari vs 7 hari sebelumnya)

{tabel_md(perubahan)}
"""


def buat_laporan(
    con: duckdb.DuckDBPyConnection,
    akhir: date | None = None,
    llm: Callable[[list[dict]], ollama.Jawaban] | None = None,
    model: str = ollama.MODEL_TEKS,
) -> tuple[str, list[str]]:
    llm = llm or (lambda m: ollama.chat(m, model=model))
    f = hitung_fakta(con, akhir)
    fakta = daftar_fakta(f)
    narasi = llm([{"role": "user", "content": PROMPT.format(fakta=fakta)}]).teks
    tidak_ditemukan = cek_angka(narasi, fakta)
    return susun_laporan(f, narasi, tidak_ditemukan, model), tidak_ditemukan


def main() -> None:
    akhir = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None
    with koneksi() as con:
        teks, tidak_ditemukan = buat_laporan(con, akhir)
        if akhir is None:
            akhir = con.sql("select max(tanggal) from mart_harga_nasional").fetchall()[0][0]
    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"laporan-mingguan-{akhir}.md"
    out.write_text(teks, encoding="utf-8")
    print(teks)
    print(f"\nTersimpan: {out}")
    if tidak_ditemukan:
        print(f"PERINGATAN: {len(tidak_ditemukan)} angka di narasi tidak ditemukan di data: {', '.join(tidak_ditemukan)}")


if __name__ == "__main__":
    main()
