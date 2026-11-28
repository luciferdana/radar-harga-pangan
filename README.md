# Radar Harga Pangan

[![CI](https://github.com/luciferdana/radar-harga-pangan/actions/workflows/ci.yml/badge.svg)](https://github.com/luciferdana/radar-harga-pangan/actions/workflows/ci.yml)

Pipeline data harga pangan harian Indonesia: dari sumber publik, ke gudang data, ke dashboard dan laporan otomatis.

**Dashboard: [radar-harga-pangan.vercel.app](https://radar-harga-pangan.vercel.app)** · API: [/docs](https://radar-harga-pangan.vercel.app/docs)

[![Dashboard Radar Harga Pangan: harga nasional cabai rawit merah, perubahan 7/30/365 hari, dan grafik tren 3 tahun](docs/dashboard.jpg)](https://radar-harga-pangan.vercel.app)

> Status: tahap 1–2 (extract, transform, gudang data dbt + 28 tes) **selesai**. Tahap 5 (lapisan LLM) **sedang dikerjakan**:
> tanya-data sudah dievaluasi dalam tiga putaran: 8/10 benar di set uji held-out dengan model lokal 3B (lihat [Evaluasi](#evaluasi)). Tahap berikutnya ada di [Rencana](#rencana).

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

### Lapisan LLM (model lokal lewat Ollama)

Dua fitur, keduanya berjalan di komputer sendiri tanpa mengirim data keluar:

**1. Tanya data dalam bahasa Indonesia** (`radar.llm.tanya`). Pertanyaan diubah menjadi SQL DuckDB, lalu
dijalankan. SQL selalu ditampilkan supaya jawabannya bisa diperiksa.

| Masalah | Penanganan |
|---|---|
| Model menulis query yang merusak data | Koneksi read-only dan tanpa akses file (perlindungan utama); hanya satu `SELECT`/`WITH`; maksimal 200 baris |
| Model salah menulis nama kolom atau komoditas | Skema (dengan catatan per kolom), daftar komoditas, dan provinsi dimasukkan ke prompt; jika query gagal, pesan error dikirim balik untuk satu kali perbaikan |
| Query jalan tapi memfilter nama yang tidak ada (mis. `wilayah = 'Sulawesi Selatan'`) sehingga hasilnya kosong tanpa error | Penjaga entitas: setiap nama di filter dicocokkan persis (termasuk huruf besar) dengan dimensi sebelum query dijalankan; jika tidak ada, model diberi nama terdekat yang sah (`wilayah 'Sulawesi'`) dan diminta memperbaiki |
| Komoditas atau provinsi yang disebut di pertanyaan lupa difilter, sehingga hasilnya angka semua komoditas | Cek cakupan: nama lengkap yang muncul di pertanyaan harus muncul di SQL |
| Pertanyaan di luar data | Model diminta menjawab "tidak bisa dijawab dari data" alih-alih mengarang |

**2. Laporan mingguan** (`radar.llm.laporan`). SQL menghitung semua angka (perubahan harga 7 hari,
lonjakan, ketimpangan); model hanya menulis narasinya. Narasi lalu diperiksa dua lapis:

| Pemeriksaan | Menangkap |
|---|---|
| `cek_angka` | angka di narasi yang tidak ada di daftar fakta (angka karangan) |
| `cek_kaitan` | angka yang ada di data tetapi dipakai untuk hal yang salah: komoditas di kalimat bukan pemilik angka itu, angka perubahan mingguan disebut "lonjakan", atau arah naik/turun terbalik |

Jika ada masalah, model diminta menulis ulang satu kali dengan daftar masalahnya; masalah yang tersisa ditampilkan di laporan.

Temuan dari laporan 27 Nov 2026 dengan `qwen2.5:3b`: narasi pertama **lolos `cek_angka`** (semua angka ada di data)
tetapi salah makna di 4 tempat. Fakta berbunyi "tidak ada lonjakan", namun model tetap menulis paragraf lonjakan dan
mengisinya dengan angka penurunan mingguan, serta menyebut "cabai merah" untuk angka milik cabai rawit merah. `cek_kaitan`
dibuat untuk kasus ini dan menandai keempatnya. Putaran perbaikan saja tidak cukup (model mengulang kesalahan yang
sama), jadi perbaikannya struktural: bagian lonjakan tidak diberikan ke model jika kosong, dan kalimat "tidak ada
lonjakan" ditulis oleh kode. Hasilnya: [laporan 27 Nov 2026](laporan/laporan-mingguan-2026-11-27.md), lolos kedua pemeriksaan.

### Evaluasi

Jawaban dinilai dari **hasil** query-nya, bukan dari teks SQL-nya (execution accuracy), dengan toleransi pembulatan 0,5%.
Kegagalan dipisah menjadi *error* (pengguna melihat ada masalah) dan *salah diam* (query jalan tapi hasilnya salah).

| Set | Isi | Dipakai untuk |
|---|---|---|
| [`eval/tanya_data.yml`](eval/tanya_data.yml) | 12 pertanyaan | pengembangan: kegagalannya dianalisis untuk memperbaiki prompt |
| [`eval/tanya_data_uji.yml`](eval/tanya_data_uji.yml) | 10 pertanyaan baru | uji (held-out) untuk v2: tidak dipakai menyetel prompt, supaya skor tidak terlalu bagus karena "menghafal" set pengembangan |
| [`eval/tanya_data_uji2.yml`](eval/tanya_data_uji2.yml) | 10 pertanyaan baru | uji (held-out) untuk v3: kegagalan di set uji pertama sudah dilihat saat menyusun v3, jadi set itu tidak bersih lagi. Set ini di-commit sebelum v3 dijalankan |

Hasil, `qwen2.5-coder:3b` di laptop (GTX 1650 4 GB):

| Versi | Pengembangan (12) | Uji 1 (10) | Uji 2 (10) | Perubahan |
|---|---|---|---|---|
| v1 | 3/12, 10,8 dtk | – | – | prompt awal: skema + 2 contoh, satu kali perbaikan error |
| v2 | 6/12, 11,4 dtk | **7/10**, 9,5 dtk | – | catatan per kolom, penjaga entitas, contoh few-shot tanpa filter yang ikut tersalin |
| v3 | 7/12, 9,4 dtk | 9/10 *(tidak bersih)* | **8/10**, 8,4 dtk | saran nama terdekat, cek cakupan pertanyaan, daftar kolom saat kolom tidak ditemukan |

Angka tebal adalah skor di set uji yang masih bersih saat versi itu dijalankan: angka inilah yang dipakai sebagai klaim.
Skor set pengembangan lebih rendah karena berisi soal-soal yang memang dipilih dari kegagalan.

Analisis kegagalan v1: salah kunci join (2), filter karangan atau tersalin dari contoh (2), menghitung ulang angka
yang sudah ada sebagai kolom (2), salah tangkap maksud "per bulan"/"tertinggi" (2), tidak menolak pertanyaan di luar data (1).
Temuan v2:
- Penjaga entitas mengubah salah diam menjadi error yang bisa diperbaiki: di `uji_provinsi_lapor_tanggal` model memfilter
  `komoditas_key` dengan nama, ditegur, lalu memperbaikinya dengan join dan menjawab benar.
- Pesan penjaga menawarkan jalan keluar "jawab *tidak bisa dijawab*". Di dua soal model memilih menyerah, padahal cukup
  mengganti `'Kalimantan Selatan'` (provinsi) dengan `'Kalimantan'` (wilayah). Ini kesalahan desain pesan, bukan model.
- Sisa kegagalan: komoditas yang disebut di pertanyaan tidak difilter (2), join `mart_lonjakan_harga` lewat kolom yang tidak
  ada (2), menghitung ulang kolom yang sudah tersedia (1), salah tangkap "kapan tertinggi" (1).

Temuan v3:
- Perbaikan lewat pesan error sekarang menyumbang sebagian besar kenaikan: di set uji 2, 2 dari 8 jawaban benar baru benar
  setelah ditegur penjaga, dan tidak ada lagi jawaban yang menyerah ke "tidak bisa dijawab" padahal datanya ada.
- Sisa kegagalan adalah logika yang tidak bisa ditangkap penjaga berbasis nama: membulatkan rasio 1,41 menjadi 1,
  memakai `min(tanggal)` untuk "kapan terendah", menghitung `count(*)` padahal kolomnya tersedia, dan join
  `mart_lonjakan_harga` lewat kolom yang tidak ada meski sudah diberi daftar kolom. Langkah berikutnya yang masuk akal
  adalah model yang lebih besar, bukan aturan prompt tambahan yang hanya cocok untuk soal-soal ini.

Detail tiap jawaban (SQL tiap percobaan dan pesan error-nya) ada di [`eval/hasil/`](eval/hasil).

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

Data tidak disertakan di repo (sekitar 100 MB); jalankan `radar.extract` untuk mengambilnya dari PIHPS.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Linux/macOS: .venv/bin/python
export PYTHONPATH=src

python -m radar.extract --start 2026-01 --end 2026-11      # tanpa --provinces = semua provinsi
python -m radar.transform
python -m pytest -q

cd dbt
dbt build --profiles-dir .      # seed + model + tes
dbt compile --profiles-dir .    # SQL analisis siap jalan di target/compiled/radar/analyses/
dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .   # dokumentasi & lineage
```

Lapisan LLM butuh [Ollama](https://ollama.com) yang sedang berjalan:

```bash
ollama pull qwen2.5-coder:3b     # untuk SQL
ollama pull qwen2.5:3b           # untuk narasi laporan

python -m radar.llm.tanya "Provinsi mana yang paling mahal untuk cabai rawit merah?"
python -m radar.llm.laporan                 # simpan ke laporan/laporan-mingguan-<tanggal>.md
python -m radar.llm.evaluasi                # akurasi model pada set evaluasi
python -m radar.llm.evaluasi --model qwen2.5:3b
```

Model bisa diganti lewat variabel lingkungan `RADAR_MODEL_SQL` dan `RADAR_MODEL_TEKS`. Jika VRAM sempit dan Ollama gagal dengan
"CUDA out of memory", isi `RADAR_NUM_GPU` (mis. `20`) supaya sebagian lapisan model dijalankan di CPU.

`python -m radar.llm.evaluasi --set eval/tanya_data_uji2.yml --label v3` menjalankan set uji dan memberi label pada file hasil.

## Dashboard (FastAPI + Svelte)

```
Svelte + TypeScript (web/)  ──fetch /api/...──▶  FastAPI (src/radar/api)  ──SQL──▶  DuckDB (read-only)
grafik: Observable Plot                           validasi parameter, model
ikon: Lucide                                      respons Pydantic, cache CDN
```

Backend hanya membaca gudang data (koneksi read-only, nama komoditas selalu dikirim sebagai parameter query) dan
menghitung semua angka dengan SQL di [`src/radar/kueri.py`](src/radar/kueri.py). Frontend hanya menampilkan dan memfilter.
Dependensi backend sengaja kecil (`requirements.txt`: FastAPI + DuckDB) supaya bisa berjalan sebagai fungsi serverless.

| Endpoint | Isi |
|---|---|
| `GET /api/meta` | rentang tanggal, jumlah provinsi, komoditas, dan baris |
| `GET /api/komoditas` | harga terakhir semua komoditas, perubahan 7/30/365 hari, seri 90 hari |
| `GET /api/komoditas/{nama}/tren?tahun=` | seri mingguan rata-rata nasional + rentang termurah–termahal |
| `GET /api/komoditas/{nama}/provinsi` | harga terakhir tiap provinsi dan perubahan 30 hari |
| `GET /api/lonjakan?hari=&komoditas=` | kejadian lonjakan harga |
| `GET /api/idul-fitri` | perubahan harga menjelang Idul Fitri per kategori per tahun |

Dokumentasi interaktif ada di `/docs` (dibuat otomatis oleh FastAPI).

**Hosting (Vercel).** FastAPI berjalan sebagai fungsi serverless Python, `public/` dilayani CDN. Gudang data tidak ada di
git, jadi deploy dilakukan dengan Vercel CLI dari mesin yang memiliki `data/radar.duckdb`; [`.vercelignore`](.vercelignore)
berupa daftar izin sehingga yang terunggah hanya API, frontend hasil build, dan gudang data (sekitar 45 MB). Deploy otomatis
dari Git dimatikan di [`vercel.json`](vercel.json): repo tidak berisi gudang data dan hasil build frontend, jadi deploy
dari commit saja akan menghasilkan situs yang rusak. Deploy hanya lewat CLI (lokal atau workflow di bawah).

**Pembaruan harian.** [Workflow terjadwal](.github/workflows/perbarui-data.yml) berjalan setiap hari pukul 19.00 WIB:
unduh tabel staging terakhir (disimpan sebagai aset rilis [`data`](https://github.com/luciferdana/radar-harga-pangan/releases/tag/data),
bukan di git) → ambil 2 bulan terakhir dari PIHPS → `transform --gabung` (baris baru menimpa baris lama berkunci sama,
jadi revisi harga ikut masuk) → `dbt build` dengan 28 tes → tes API → build frontend → deploy ke Vercel → unggah
tabel staging baru. Jika tidak ada data baru (akhir pekan, libur) deploy dilewati; jika PIHPS atau tes gagal, job
berhenti sebelum deploy sehingga dashboard tetap memakai data terakhir yang lolos tes.

```bash
cd web && npm ci && npm run build && cd ..     # build frontend ke public/
npx vercel deploy --prod                       # deploy (setelah vercel login)
uvicorn app:app --reload                       # http://localhost:8000 (frontend + API)

cd web && npm run dev                          # pengembangan frontend; /api diteruskan ke port 8000
```

## CI

[GitHub Actions](.github/workflows/ci.yml) berjalan di setiap push ke `main`:

| Job | Isi |
|---|---|
| `tes` | semua unit test pytest (transform, penjaga SQL, perbaikan error; model LLM diganti fungsi palsu sehingga tanpa Ollama) |
| `dbt` | membangun gudang data dari sampel 2 bulan data asli ([`tests/fixtures/`](tests/fixtures), 50 KB), menjalankan 28 tes kualitas data, lalu memastikan 32 SQL acuan di set evaluasi dan semua endpoint API bekerja terhadap gudang itu |
| `web` | pemeriksaan tipe (svelte-check + TypeScript) dan build frontend |

Data lengkap tidak ada di repo, jadi CI memeriksa logika dan skema, bukan angka akhirnya.

## Rencana

1. ~~Extract & transform~~
2. ~~Gudang data DuckDB + model dbt (skema bintang) + tes kualitas data~~
3. Orkestrasi harian (Airflow/Dagster) + Docker
4. ~~Dashboard: FastAPI + Svelte (tren, peta provinsi, lonjakan, efek Idul Fitri), online di Vercel, data diperbarui otomatis setiap hari~~
5. ~~LLM: laporan mingguan dengan dua lapis pemeriksaan angka + tanya data (8/10 di set uji held-out)~~, keduanya dengan model lokal; tanya-data di dashboard web *berikutnya* (butuh API LLM, Ollama tidak bisa di Vercel)
6. ~~CI (GitHub Actions) + pembaruan data dan deploy harian terjadwal~~
