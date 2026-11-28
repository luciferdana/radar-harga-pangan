"""Akses gudang data untuk LLM: koneksi aman, pengecekan SQL, dan deskripsi skema untuk prompt.

Keamanan berlapis:
  1. Koneksi DuckDB read-only dan tanpa akses file (enable_external_access=False).
     Ini perlindungan utama: walaupun model menulis DROP/COPY/read_csv, DuckDB menolaknya.
  2. periksa_sql(): hanya satu pernyataan SELECT/WITH. Ini bukan perlindungan utama, tujuannya
     memberi pesan yang jelas dan menolak lebih awal.
  3. Hasil dibatasi BATAS_BARIS baris.

Selain keamanan, ada penjaga ketepatan: periksa_entitas() menolak query yang memfilter nama komoditas,
provinsi, wilayah, atau kategori yang tidak ada di data. Tanpa penjaga ini, query seperti
wilayah = 'Sulawesi Selatan' tetap jalan dan mengembalikan 0 baris tanpa error, jadi kesalahannya diam.
"""

from __future__ import annotations

import difflib
import re
from pathlib import Path

import duckdb
import pandas as pd

DB_PATH = Path("data/radar.duckdb")
BATAS_BARIS = 200
TABEL = ["mart_harga_nasional", "mart_lonjakan_harga", "fct_harga_harian", "dim_provinsi", "dim_komoditas", "dim_tanggal"]

KETERANGAN = {
    "mart_harga_nasional": "Satu baris per tanggal x komoditas. Ringkasan nasional dari semua provinsi yang melapor.",
    "mart_lonjakan_harga": "Satu baris per kejadian lonjakan: harga di satu provinsi >= 25% di atas median 28 hari sebelumnya.",
    "fct_harga_harian": "Satu baris per tanggal x provinsi x komoditas. Harga pasar tradisional (rupiah, integer). harga bisa NULL jika provinsi tidak melapor.",
    "dim_provinsi": "34 provinsi. wilayah: Jawa, Sumatera, Kalimantan, Sulawesi, Bali & Nusa Tenggara, Maluku & Papua.",
    "dim_komoditas": "Daftar komoditas (subkomoditas) beserta kategori dan satuan. komoditas_key dipakai untuk join ke fct_harga_harian.",
    "dim_tanggal": "Kalender. hari_besar berisi nama hari raya; hari_menuju_idul_fitri = selisih hari ke Idul Fitri berikutnya.",
}

# Catatan per kolom yang sering disalahpahami model. Hasil evaluasi pertama (3/12 benar) menunjukkan
# model memfilter komoditas_key dengan nama komoditas dan menghitung count(*) padahal jumlah provinsi
# sudah tersedia sebagai kolom; catatan ini menjawab kesalahan-kesalahan itu secara umum.
CATATAN_KOLOM = {
    "mart_harga_nasional": {
        "harga_rata2": "rata-rata harga semua provinsi yang melapor pada tanggal itu",
        "jumlah_provinsi_lapor": "berapa provinsi yang melapor (jangan pakai count(*))",
        "provinsi_termurah": "nama provinsi dengan harga terendah pada tanggal itu",
        "provinsi_termahal": "nama provinsi dengan harga tertinggi pada tanggal itu",
        "rasio_termahal_termurah": "harga_termahal / harga_termurah (berapa kali lipat)",
    },
    "mart_lonjakan_harga": {
        "komoditas": "nama komoditas sudah berupa teks; tabel ini tidak perlu join",
        "naik_pct": "persen kenaikan terhadap median_28h; setiap baris sudah pasti lonjakan",
    },
    "fct_harga_harian": {
        "komoditas_key": "kode hash, BUKAN nama. Filter nama lewat join dim_komoditas using (komoditas_key)",
        "province_id": "angka. Filter nama provinsi lewat join dim_provinsi using (province_id)",
        "harga": "harga di satu provinsi pada satu tanggal",
        "perubahan_pct": "persen perubahan dari harga hari lapor sebelumnya",
    },
}

# Kolom teks yang nilainya harus persis salah satu nama di dimensi.
KOLOM_ENTITAS = {
    "provinsi_termahal": "provinsi",
    "provinsi_termurah": "provinsi",
    "komoditas": "komoditas",
    "provinsi": "provinsi",
    "wilayah": "wilayah",
    "kategori": "kategori",
}

_TERLARANG = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|export|import|install|load|pragma|set|call|checkpoint)\b",
    re.IGNORECASE,
)


class SQLDitolak(ValueError):
    pass


class EntitasTidakDikenal(SQLDitolak):
    """Query memfilter nama yang tidak ada di data. Pesannya dikirim balik ke model untuk perbaikan."""


def koneksi(path: Path = DB_PATH) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path), read_only=True, config={"enable_external_access": False})


def ambil_sql(teks: str) -> str:
    """Ambil SQL dari jawaban model (model sering membungkusnya dengan ```sql ... ```)."""
    blok = re.search(r"```(?:sql)?\s*(.*?)```", teks, re.DOTALL | re.IGNORECASE)
    sql = blok.group(1) if blok else teks
    return sql.strip().rstrip(";").strip()


def periksa_sql(sql: str) -> str:
    bersih = re.sub(r"--[^\n]*", "", sql).strip()
    if not bersih:
        raise SQLDitolak("SQL kosong.")
    if ";" in bersih:
        raise SQLDitolak("Hanya boleh satu pernyataan SQL.")
    if not re.match(r"^(select|with)\b", bersih, re.IGNORECASE):
        raise SQLDitolak("Hanya pernyataan SELECT atau WITH yang diizinkan.")
    tanpa_string = re.sub(r"'[^']*'", "''", bersih)
    if m := _TERLARANG.search(tanpa_string):
        raise SQLDitolak(f"Kata kunci '{m.group(1)}' tidak diizinkan.")
    return bersih


def nilai_entitas(con: duckdb.DuckDBPyConnection) -> dict[str, set[str]]:
    """Semua nama yang sah per jenis entitas, persis seperti di data."""
    ambil = lambda q: {r[0] for r in con.sql(q).fetchall()}
    return {
        "komoditas": ambil("select distinct komoditas from dim_komoditas"),
        "kategori": ambil("select distinct kategori from dim_komoditas"),
        "provinsi": ambil("select distinct provinsi from dim_provinsi"),
        "wilayah": ambil("select distinct wilayah from dim_provinsi"),
    }


_FILTER = re.compile(
    r"\b(?:\w+\.)?(" + "|".join(KOLOM_ENTITAS) + r")\s*(?:=\s*('[^']*')|in\s*\(([^)]*)\))",
    re.IGNORECASE,
)
_KODE_DENGAN_TEKS = re.compile(r"\b(?:\w+\.)?(komoditas_key|province_id)\s*(?:=|in\s*\()\s*'([^']*)'", re.IGNORECASE)


def periksa_entitas(sql: str, sah: dict[str, set[str]]) -> None:
    """Tolak filter dengan nama yang tidak ada di data, dengan pesan yang membantu model memperbaiki.

    Hanya memeriksa pola kolom = 'nilai' dan kolom in ('a', 'b'). Pola lain (like, lower(...)) dibiarkan:
    penjaga ini menangkap kesalahan yang umum, bukan pengganti evaluasi.
    """
    if m := _KODE_DENGAN_TEKS.search(sql):
        kolom, nilai = m.group(1).lower(), m.group(2)
        dim = "dim_komoditas using (komoditas_key)" if kolom == "komoditas_key" else "dim_provinsi using (province_id)"
        raise EntitasTidakDikenal(f"{kolom} bukan nama, jadi {kolom} = '{nilai}' tidak akan cocok. Join {dim} lalu filter nama-nya.")

    salah = []
    for m in _FILTER.finditer(sql):
        jenis = KOLOM_ENTITAS[m.group(1).lower()]
        if jenis not in sah:
            continue
        literal = re.findall(r"'([^']*)'", m.group(2) or m.group(3) or "")
        # Persis, termasuk huruf besar: '=' di DuckDB peka huruf besar, jadi 'cabai rawit merah' tidak cocok.
        salah += [(jenis, v) for v in literal if v not in sah[jenis]]
    if not salah:
        return

    # Versi v2 selalu menawarkan "jawab tidak bisa dijawab", dan model memilih menyerah padahal cukup mengganti
    # nama. Sekarang tawaran itu hanya muncul jika tidak ada nama yang mirip sama sekali.
    saran, tak_dikenal = [], []
    for jenis, v in salah:
        if s := _nama_terdekat(v, sah[jenis]):
            lain = next((j for j, nama in sah.items() if j != jenis and v.lower() in {n.lower() for n in nama}), None)
            sebab = f"'{v}' adalah nama {lain}, bukan {jenis}" if lain else f"{jenis} '{v}' tidak ada"
            saran.append(f"{sebab}; ganti dengan {jenis} '{s}'")
        else:
            tak_dikenal.append(f"{jenis} '{v}'")
    pesan = "; ".join(saran)
    if tak_dikenal:
        pesan += ("; " if pesan else "") + (
            f"{', '.join(tak_dikenal)} tidak ada di data. Jika pertanyaan memang menanyakan barang atau daerah yang tidak "
            "ada di data, jawab dengan select 'tidak bisa dijawab dari data' as pesan"
        )
    raise EntitasTidakDikenal(pesan + ".")


def _nama_terdekat(v: str, pilihan: set[str]) -> str | None:
    """Nama sah yang paling mirip (abaikan huruf besar), mis. 'Kalimantan Selatan' -> 'Kalimantan' untuk wilayah."""
    peta = {p.lower(): p for p in pilihan}
    if v.lower() in peta:
        return peta[v.lower()]
    # Nama sah yang menjadi bagian dari nilai (wilayah 'Kalimantan' di dalam 'Kalimantan Selatan') diutamakan.
    bagian = [p for k, p in peta.items() if k in v.lower()]
    if bagian:
        return max(bagian, key=len)
    mirip = difflib.get_close_matches(v.lower(), list(peta), n=1, cutoff=0.6)
    return peta[mirip[0]] if mirip else None


def periksa_cakupan(pertanyaan: str, sql: str, sah: dict[str, set[str]]) -> None:
    """Komoditas dan provinsi yang disebut di pertanyaan harus muncul di SQL.

    Menangkap kesalahan diam yang sering terjadi: model menghitung lonjakan di Jawa Tengah tetapi lupa memfilter
    komoditas yang ditanyakan, sehingga hasilnya angka semua komoditas. Jawaban penolakan tidak diperiksa.
    """
    if "tidak bisa dijawab" in sql.lower():
        return
    q, s = pertanyaan.lower(), sql.lower()
    hilang = [
        f"{jenis} '{nama}'"
        for jenis in ("komoditas", "provinsi")
        for nama in sorted(sah.get(jenis, ()))
        if nama.lower() in q and nama.lower() not in s
    ]
    if hilang:
        raise EntitasTidakDikenal(
            f"Pertanyaan menyebut {', '.join(hilang)}, tetapi query tidak memfilternya. Tambahkan filter itu."
        )


def petunjuk_kolom(sql: str, con: duckdb.DuckDBPyConnection) -> str:
    """Daftar kolom tabel yang dipakai query, untuk ditempel ke pesan error 'kolom tidak ditemukan'."""
    dipakai = [t for t in TABEL if re.search(rf"\b{t}\b", sql, re.IGNORECASE)]
    baris = []
    for t in dipakai:
        kolom = [r[0] for r in con.sql(
            f"select column_name from information_schema.columns where table_name = '{t}' order by ordinal_position"
        ).fetchall()]
        baris.append(f"{t}: {', '.join(kolom)}")
    return "\nKolom yang ada:\n" + "\n".join(baris) if baris else ""


def jalankan(con: duckdb.DuckDBPyConnection, sql: str) -> pd.DataFrame:
    aman = periksa_sql(sql)
    return con.sql(f"select * from ({aman}) as hasil limit {BATAS_BARIS}").df()


def deskripsi_skema(con: duckdb.DuckDBPyConnection) -> str:
    """Skema tabel + nilai yang mungkin, ditulis untuk dibaca model.

    Daftar komoditas dan provinsi ikut dimasukkan supaya model memakai nama persis seperti di data
    ('Cabai Rawit Merah', bukan 'cabe rawit').
    """
    bagian = []
    for t in TABEL:
        kolom = con.sql(
            "select column_name, data_type from information_schema.columns "
            f"where table_name = '{t}' order by ordinal_position"
        ).fetchall()
        isi = ", ".join(f"{n} {tipe}" for n, tipe in kolom)
        catatan = "".join(f"\n    {n}: {c}" for n, c in CATATAN_KOLOM.get(t, {}).items())
        bagian.append(f"- {t}({isi})\n  {KETERANGAN[t]}{catatan}")

    komoditas = con.sql(
        "select kategori, string_agg(komoditas, '; ' order by komoditas) from dim_komoditas group by 1 order by 1"
    ).fetchall()
    provinsi = con.sql("select string_agg(provinsi, '; ' order by provinsi) from dim_provinsi").fetchall()[0][0]
    rentang = con.sql("select min(tanggal), max(tanggal) from mart_harga_nasional").fetchall()[0]

    return (
        "Tabel:\n"
        + "\n".join(bagian)
        + "\n\nKomoditas per kategori (pakai nama persis):\n"
        + "\n".join(f"- {k}: {v}" for k, v in komoditas)
        + f"\n\nProvinsi: {provinsi}"
        + f"\n\nData tersedia {rentang[0]} sampai {rentang[1]}. 'Tanggal terakhir' berarti {rentang[1]}."
    )
