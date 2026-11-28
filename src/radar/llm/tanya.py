"""Tanya data dalam bahasa Indonesia: pertanyaan -> SQL -> hasil.

Alur:
  1. Model menerima skema (dengan catatan per kolom) + beberapa contoh, lalu menulis satu query DuckDB.
  2. Query diperiksa: hanya SELECT (keamanan) dan semua nama yang difilter harus ada di data (ketepatan).
  3. Query dijalankan di koneksi read-only.
  4. Jika langkah 2 atau 3 gagal, pesan error dikirim balik ke model untuk satu kali perbaikan.
SQL selalu ditampilkan ke pengguna supaya jawabannya bisa diperiksa, bukan dipercaya begitu saja.

    python -m radar.llm.tanya "Provinsi mana yang paling mahal untuk cabai rawit merah minggu ini?"
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Callable

import duckdb
import pandas as pd

from radar.llm import ollama
from radar.llm.db import (
    SQLDitolak,
    ambil_sql,
    deskripsi_skema,
    jalankan,
    koneksi,
    nilai_entitas,
    periksa_cakupan,
    periksa_entitas,
    petunjuk_kolom,
)

# Contoh dipilih untuk mengajarkan POLA, bukan menjawab pertanyaan evaluasi:
#   1. angka nasional dari mart (tanpa join);
#   2. angka per provinsi dari tabel fakta: join ke dimensi untuk memfilter NAMA, satu baris per bulan;
#   3. menolak pertanyaan tentang barang yang tidak ada di data.
# Versi pertama memakai contoh dengan filter p.wilayah = 'Jawa', dan model menyalin filter itu ke
# pertanyaan lain yang tidak menyebut Jawa. Karena itu contoh di sini tidak memakai filter tambahan.
CONTOH = [
    (
        "Berapa harga rata-rata nasional telur ayam pada tanggal terakhir?",
        "select tanggal, harga_rata2 from mart_harga_nasional\n"
        "where komoditas = 'Telur Ayam Ras Segar'\n"
        "  and tanggal = (select max(tanggal) from mart_harga_nasional)",
    ),
    (
        "Rata-rata harga beras kualitas super I per bulan di Jawa Timur selama 2026",
        "select month(f.tanggal) as bulan, round(avg(f.harga)) as harga_rata2\n"
        "from fct_harga_harian f\n"
        "join dim_provinsi p using (province_id)\n"
        "join dim_komoditas k using (komoditas_key)\n"
        "where k.komoditas = 'Beras Kualitas Super I' and p.provinsi = 'Jawa Timur'\n"
        "  and year(f.tanggal) = 2026\n"
        "group by 1 order by 1",
    ),
    (
        "Berapa harga emas di Surabaya hari ini?",
        "select 'tidak bisa dijawab dari data' as pesan",
    ),
]

ATURAN = """Kamu menulis satu query SQL DuckDB untuk menjawab pertanyaan tentang harga pangan Indonesia.
Aturan:
- Tulis HANYA satu pernyataan SELECT di dalam blok ```sql```, tanpa penjelasan.
- Pakai nama tabel, kolom, komoditas, dan provinsi persis seperti di skema.
- Filter HANYA yang disebut di pertanyaan. Jangan menambah provinsi, wilayah, atau kategori sendiri.
- Utamakan mart_harga_nasional untuk angka nasional dan mart_lonjakan_harga untuk lonjakan.
  Pakai fct_harga_harian + dim_provinsi + dim_komoditas untuk angka per provinsi atau per wilayah.
- Jika jawabannya sudah ada sebagai kolom (jumlah_provinsi_lapor, provinsi_termahal, rasio_termahal_termurah),
  ambil kolom itu, jangan dihitung ulang.
- "Per bulan" / "per provinsi" berarti satu baris per bulan / provinsi (group by).
  "Kapan tertinggi/terendah" berarti order by harga lalu limit 1, tampilkan tanggal dan harganya.
- Harga dalam rupiah. Kolom harga bisa NULL; avg() sudah mengabaikan NULL.
- Untuk tanggal pakai literal date 'YYYY-MM-DD'. Fungsi tanggal DuckDB: year(), month(), date_trunc().
- Jika yang ditanya tidak ada di data (barang selain komoditas di daftar, atau data selain harga),
  tulis: select 'tidak bisa dijawab dari data' as pesan"""


@dataclass
class HasilTanya:
    pertanyaan: str
    sql: str
    data: pd.DataFrame | None
    error: str | None = None
    percobaan: int = 1
    detik: float = 0.0
    riwayat: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def susun_pesan(pertanyaan: str, skema: str) -> list[dict]:
    pesan = [{"role": "system", "content": f"{ATURAN}\n\n{skema}"}]
    for q, sql in CONTOH:
        pesan += [{"role": "user", "content": q}, {"role": "assistant", "content": f"```sql\n{sql}\n```"}]
    pesan.append({"role": "user", "content": pertanyaan})
    return pesan


def tanya(
    pertanyaan: str,
    con: duckdb.DuckDBPyConnection,
    llm: Callable[[list[dict]], ollama.Jawaban] | None = None,
    skema: str | None = None,
    entitas: dict[str, set[str]] | None = None,
    maks_percobaan: int = 2,
) -> HasilTanya:
    llm = llm or (lambda m: ollama.chat(m, model=ollama.MODEL_SQL))
    entitas = nilai_entitas(con) if entitas is None else entitas
    pesan = susun_pesan(pertanyaan, skema or deskripsi_skema(con))
    hasil = HasilTanya(pertanyaan=pertanyaan, sql="", data=None)

    for ke in range(1, maks_percobaan + 1):
        jawaban = llm(pesan)
        hasil.detik = round(hasil.detik + jawaban.detik, 1)
        hasil.percobaan = ke
        hasil.sql = ambil_sql(jawaban.teks)
        hasil.riwayat.append(hasil.sql)
        try:
            periksa_entitas(hasil.sql, entitas)
            periksa_cakupan(pertanyaan, hasil.sql, entitas)
            hasil.data = jalankan(con, hasil.sql)
            hasil.error = None
            return hasil
        except (SQLDitolak, duckdb.Error) as e:
            hasil.error = str(e).splitlines()[0]
            hasil.errors.append(hasil.error)
            hasil.data = None
            # Error "kolom tidak ada" dari DuckDB tidak menyebut kolom mana yang ada; tanpa itu model menebak lagi.
            petunjuk = petunjuk_kolom(hasil.sql, con) if isinstance(e, duckdb.BinderException) else ""
            pesan += [
                {"role": "assistant", "content": jawaban.teks},
                {"role": "user", "content": f"Query itu gagal dengan error:\n{hasil.error}{petunjuk}\nPerbaiki dan tulis ulang query-nya."},
            ]
    return hasil


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit('Pemakaian: python -m radar.llm.tanya "pertanyaan"')
    pertanyaan = " ".join(sys.argv[1:])
    with koneksi() as con:
        h = tanya(pertanyaan, con)
    print(f"\nSQL ({h.percobaan} percobaan, {h.detik} detik):\n{h.sql}\n")
    if h.error:
        print(f"Gagal: {h.error}")
        sys.exit(1)
    print(h.data.to_string(index=False) if not h.data.empty else "(tidak ada baris)")


if __name__ == "__main__":
    main()
