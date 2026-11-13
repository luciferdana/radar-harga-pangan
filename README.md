# Radar Harga Pangan

Pipeline data harga pangan harian Indonesia: dari sumber publik, ke gudang data, ke dashboard dan laporan otomatis.

> Status: **tahap 2 — gudang data DuckDB + dbt** selesai. Tahap berikutnya ada di [Rencana](#rencana).

## Sumber data

[PIHPS Nasional — Bank Indonesia](https://www.bi.go.id/hargapangan): harga harian pasar tradisional, 34 provinsi, sejak 2020.
Data diambil lewat endpoint yang dipakai halaman PIHPS sendiri (bukan API resmi yang didokumentasikan), maksimal sekali sehari dengan jeda antar-permintaan.

## Alur

```
PIHPS (JSON, format lebar)
   │  radar.extract   → data/raw/pihps/prov=<id>/<YYYY-MM>.json   (apa adanya + metadata)
   ▼
raw layer
   │  radar.transform → data/staging/harga_harian.parquet         (rapi, satu baris per tanggal-provinsi-komoditas)
   ▼
staging
   │  dbt (DuckDB)    → data/radar.duckdb
   ▼
gudang data: skema bintang + mart analisis + tes kualitas data
```

### Tahap transform (Python)

| Masalah di data mentah | Penanganan |
|---|---|
| Satu kolom per tanggal | Diubah ke format panjang |
| Harga berupa teks `"16,500"` | Jadi integer rupiah |
| Sel kosong / `"-"` | `NULL`, bukan 0 |
| Baris kategori bercampur subkomoditas | Kolom `kategori` + `is_kategori` |
| Nama berakhiran spasi | Dinormalkan |
| Bulan berjalan diambil ulang | Deduplikasi per kunci |

### Gudang data (dbt + DuckDB)

```
                 dim_tanggal (kalender + Idul Fitri/Adha/Natal, hari_menuju_idul_fitri)
                      │
dim_provinsi ── fct_harga_harian ── dim_komoditas
(+ wilayah)     grain: tanggal × provinsi × subkomoditas
                harga, harga_sebelumnya, perubahan_pct
                      │
        ┌─────────────┴──────────────┐
mart_harga_nasional            mart_lonjakan_harga
rata-rata, termurah/termahal,  harga ≥ 25% di atas median
rasio ketimpangan antarprovinsi 28 hari sebelumnya
```

Keputusan desain:

- **Fakta hanya memakai subkomoditas.** Baris kategori di PIHPS ternyata tidak selalu sama dengan rata-rata subkomoditasnya (lihat tes rekonsiliasi), jadi kategori dihitung ulang dari subkomoditas supaya tidak dihitung dua kali.
- **Median, bukan rata-rata,** untuk patokan lonjakan, supaya satu hari aneh di masa lalu tidak menggeser patokan.
- **Harga kosong tetap `NULL`.** `harga_sebelumnya` memakai laporan terakhir yang tidak kosong.

### Tes kualitas data (28 tes)

| Jenis | Contoh | Jika gagal |
|---|---|---|
| Keunikan grain | `tanggal × provinsi × komoditas` unik di fakta | error |
| Integritas referensial | setiap baris fakta punya pasangan di dimensi | error |
| Validitas | harga Rp1.000–Rp500.000; wilayah termasuk daftar yang diizinkan | error |
| Rekonsiliasi | harga kategori vs rata-rata subkomoditas (selisih > 5%) | warn |
| Anomali | perubahan harian > 80% | warn |
| Kelengkapan | provinsi dengan > 20% harga kosong dalam 30 hari terakhir | warn |

Tes `warn` mencatat masalah di sumber tanpa menghentikan pipeline; tes `error` menghentikannya.

## Temuan

Data 1 Jan 2020 – 12 Nov 2026, 34 provinsi, 1,24 juta baris harga subkomoditas.
SQL tiap temuan ada di [`dbt/analyses/`](dbt/analyses).

**1. Harga kategori di sumber tidak konsisten dengan subkomoditasnya.**
22.441 dari 590.953 baris kategori (3,8%) berselisih lebih dari 5% dengan rata-rata subkomoditasnya,
termasuk kategori yang subkomoditasnya hanya satu (Bawang Merah). Karena itu kategori tidak dipakai sebagai fakta.

**2. Menjelang Idul Fitri, yang naik paling konsisten bukan cabai.**
Rata-rata harga 1–14 hari sebelum Idul Fitri dibanding 45–90 hari sebelumnya, 2020–2026:

| Kategori | Rata-rata | Rentang per tahun | Tahun naik |
|---|---|---|---|
| Minyak Goreng | +5,2% | −0,5% s/d +29,8% | 6 dari 7 |
| Daging Sapi | +2,5% | +1,0% s/d +5,3% | 7 dari 7 |
| Beras | +1,1% | −0,5% s/d +4,9% | 5 dari 7 |
| Cabai Merah | −5,0% | −25,0% s/d +16,5% | 3 dari 7 |
| Cabai Rawit | −6,2% | −25,3% s/d +24,2% | 2 dari 7 |

Data 2026 saja menunjukkan cabai rawit naik 24% — kesimpulan yang terbalik kalau hanya melihat satu tahun.

**3. Ketimpangan antarprovinsi terbesar ada di cabai.**
Selama setahun terakhir, harga cabai rawit hijau di provinsi termahal rata-rata 4,0× provinsi termurah;
beras berkisar 1,4–1,7×.

Batasan: angka adalah rata-rata harga pasar tradisional yang dilaporkan PIHPS, bukan harga konsumen nasional;
beberapa provinsi punya laporan kosong (mis. Kepulauan Riau 36% kosong dalam 30 hari terakhir),
sehingga peringkat "termurah/termahal" untuk provinsi tersebut perlu dibaca hati-hati.

## Menjalankan

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Linux/macOS: .venv/bin/python
export PYTHONPATH=src

python -m radar.extract --start 2026-01 --end 2026-11      # tanpa --provinces = semua provinsi
python -m radar.transform
python -m pytest -q

cd dbt
dbt build --profiles-dir .      # seed + model + tes
dbt compile --profiles-dir .    # SQL analisis siap jalan di target/compiled/radar/analyses/
dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .   # dokumentasi & lineage
```

## Rencana

1. ~~Extract & transform~~
2. ~~Gudang data DuckDB + model dbt (skema bintang) + tes kualitas data~~
3. Orkestrasi harian (Airflow/Dagster) + Docker
4. Dashboard (tren, perbandingan provinsi, deteksi lonjakan harga)
5. LLM: laporan mingguan otomatis + tanya data dalam bahasa Indonesia (SQL ditampilkan)
6. CI/CD (GitHub Actions) + deploy online
