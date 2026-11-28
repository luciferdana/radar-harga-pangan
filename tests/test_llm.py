"""Tes lapisan LLM tanpa model sungguhan: model diganti fungsi palsu supaya tes cepat dan pasti."""

from datetime import date

import duckdb
import pandas as pd
import pytest

from radar.llm.db import EntitasTidakDikenal, SQLDitolak, ambil_sql, jalankan, koneksi, periksa_cakupan, periksa_entitas, periksa_sql
from radar.llm.evaluasi import cocok
from radar.llm.laporan import Butir, buat_laporan, cek_angka, cek_kaitan, persen, rupiah
from radar.llm.ollama import Jawaban
from radar.llm.tanya import tanya


@pytest.fixture
def con(tmp_path):
    path = tmp_path / "mini.duckdb"
    with duckdb.connect(str(path)) as tulis:
        tulis.execute("create table mart_harga_nasional (tanggal date, komoditas varchar, harga_rata2 integer)")
        tulis.execute(
            "insert into mart_harga_nasional values "
            "('2026-11-11', 'Telur Ayam Ras Segar', 29000), ('2026-11-12', 'Telur Ayam Ras Segar', 29100)"
        )
    with koneksi(path) as c:
        yield c


def test_ambil_sql_dari_blok_kode():
    assert ambil_sql("Berikut query:\n```sql\nselect 1;\n```\nSemoga membantu") == "select 1"
    assert ambil_sql("SELECT 2") == "SELECT 2"


@pytest.mark.parametrize(
    "sql",
    ["drop table mart_harga_nasional", "select 1; drop table x", "delete from fct_harga_harian", "with a as (select 1) insert into x select * from a"],
)
def test_periksa_sql_menolak_perubahan_data(sql):
    with pytest.raises(SQLDitolak):
        periksa_sql(sql)


def test_periksa_sql_mengizinkan_kata_terlarang_di_dalam_string():
    assert periksa_sql("select 'harga drop tajam' as catatan")


def test_koneksi_read_only_dan_tanpa_akses_file(con):
    with pytest.raises(duckdb.Error):
        con.sql("select * from read_csv('README.md')").fetchall()
    with pytest.raises(duckdb.Error):
        con.execute("create table x as select 1")


def test_jalankan_membatasi_jumlah_baris(con):
    assert len(jalankan(con, "select * from range(1000)")) == 200


def test_tanya_memperbaiki_sql_setelah_error(con):
    jawaban = iter([
        "```sql\nselect harga from mart_harga_nasional\n```",  # kolom salah -> error
        "```sql\nselect max(harga_rata2) as harga from mart_harga_nasional\n```",
    ])
    pesan_terkirim = []

    def llm_palsu(pesan):
        pesan_terkirim.append(pesan[-1]["content"])
        return Jawaban(next(jawaban), 0.1, None, None)

    h = tanya("harga telur terbaru?", con, llm=llm_palsu, skema="(skema)", entitas={})
    assert h.error is None and h.percobaan == 2
    assert h.data.iloc[0, 0] == 29100
    assert "error" in pesan_terkirim[1].lower()  # pesan error dikirim balik ke model


def test_tanya_menyerah_setelah_batas_percobaan(con):
    h = tanya("x", con, llm=lambda p: Jawaban("drop table x", 0.1, None, None), skema="(skema)", entitas={})
    assert h.data is None and h.percobaan == 2 and "SELECT" in h.error


def test_format_angka_indonesia():
    assert rupiah(45250.4) == "Rp45.250"
    assert persen(3.26) == "+3,3%"
    assert persen(-1.04) == "-1,0%"


def test_cek_angka_menandai_angka_karangan():
    fakta = "- Cabai: Rp45.250 -> Rp46.000 (+1,7%) pada 12 November 2026"
    narasi = "Harga cabai naik +1,7% menjadi Rp46.000. Di 3 provinsi harganya Rp50.000."
    assert cek_angka(narasi, fakta) == ["3", "50.000"]


def test_cocok_toleran_pembulatan_dan_kolom_tambahan():
    acuan = pd.DataFrame({"harga": [29039.4]})
    model = pd.DataFrame({"komoditas": ["Telur Ayam Ras Segar"], "harga": [29039]})
    assert cocok(model, acuan)


def test_cocok_memperhatikan_urutan_jika_diminta():
    acuan = pd.DataFrame({"provinsi": ["Papua", "Maluku"], "harga": [2, 1]})
    terbalik = acuan.iloc[::-1]
    assert cocok(terbalik, acuan, urut=False)
    assert not cocok(terbalik, acuan, urut=True)


def test_cocok_tanggal():
    assert cocok(pd.DataFrame({"t": [pd.Timestamp("2026-03-25")]}), pd.DataFrame({"t": [date(2026, 3, 25)]}))


SAH = {
    "komoditas": {"Cabai Rawit Merah", "Beras Kualitas Medium I", "Bawang Merah Ukuran Sedang"},
    "kategori": {"Cabai Rawit", "Beras"},
    "provinsi": {"DKI Jakarta", "Jawa Tengah", "Kalimantan Selatan"},
    "wilayah": {"Jawa", "Sulawesi", "Kalimantan"},
}


@pytest.mark.parametrize(
    "sql",
    [
        # Tiga query salah-diam dari evaluasi pertama: jalan tanpa error tetapi hasilnya kosong.
        "select harga from fct_harga_harian where komoditas_key = 'Beras Kualitas Medium I'",
        "select count(*) from mart_lonjakan_harga where wilayah = 'Sulawesi Selatan' and komoditas = 'Cabai Rawit Merah'",
        "select harga from fct_harga_harian where komoditas_key = 'Bensin Pertalite'",
        "select * from fct_harga_harian f join dim_provinsi p using (province_id) where p.provinsi in ('DKI Jakarta', 'Jakarta')",
        # '=' di DuckDB peka huruf besar: huruf kecil semua akan menghasilkan 0 baris.
        "select * from mart_harga_nasional where komoditas = 'cabai rawit merah'",
    ],
)
def test_periksa_entitas_menolak_nama_yang_tidak_ada(sql):
    with pytest.raises(EntitasTidakDikenal):
        periksa_entitas(sql, SAH)


@pytest.mark.parametrize(
    "sql",
    [
        "select * from mart_harga_nasional where komoditas = 'Cabai Rawit Merah'",
        "select * from x p where p.wilayah in ('Jawa', 'Sulawesi') and kategori = 'Beras'",
        "select provinsi_termahal from mart_harga_nasional where komoditas = 'Cabai Rawit Merah'",
        "select 'tidak bisa dijawab dari data' as pesan",
    ],
)
def test_periksa_entitas_meloloskan_nama_yang_sah(sql):
    periksa_entitas(sql, SAH)


@pytest.mark.parametrize(
    "sql, saran",
    [
        # Dua kasus nyata dari evaluasi v2: model menulis provinsi di kolom wilayah lalu memilih menyerah.
        ("select * from f where p.wilayah = 'Kalimantan Selatan'", "'Kalimantan Selatan' adalah nama provinsi, bukan wilayah; ganti dengan wilayah 'Kalimantan'"),
        ("select * from mart_lonjakan_harga where wilayah = 'Sulawesi Selatan'", "ganti dengan wilayah 'Sulawesi'"),
        ("select * from m where komoditas = 'cabai rawit merah'", "ganti dengan komoditas 'Cabai Rawit Merah'"),
        ("select * from f where p.provinsi = 'Jakarta'", "ganti dengan provinsi 'DKI Jakarta'"),
    ],
)
def test_periksa_entitas_menyarankan_nama_terdekat_tanpa_tawaran_menyerah(sql, saran):
    with pytest.raises(EntitasTidakDikenal) as e:
        periksa_entitas(sql, SAH)
    assert saran in str(e.value)
    assert "tidak bisa dijawab" not in str(e.value)


def test_periksa_entitas_menawarkan_penolakan_hanya_jika_tidak_ada_yang_mirip():
    with pytest.raises(EntitasTidakDikenal, match="tidak bisa dijawab"):
        periksa_entitas("select * from m where komoditas = 'Bensin Pertalite'", SAH)


def test_periksa_cakupan_menangkap_komoditas_yang_lupa_difilter():
    # Kasus nyata dari evaluasi v2: lonjakan dihitung untuk semua komoditas, bukan hanya bawang merah.
    with pytest.raises(EntitasTidakDikenal, match="Bawang Merah Ukuran Sedang"):
        periksa_cakupan(
            "Berapa kali harga bawang merah ukuran sedang melonjak di Jawa Tengah?",
            "select count(*) from mart_lonjakan_harga where provinsi = 'Jawa Tengah'",
            SAH,
        )


@pytest.mark.parametrize(
    "pertanyaan, sql",
    [
        ("Harga cabai rawit merah di DKI Jakarta?", "select * from f where k.komoditas = 'Cabai Rawit Merah' and p.provinsi = 'DKI Jakarta'"),
        ("Berapa produksi beras di Jawa Tengah?", "select 'tidak bisa dijawab dari data' as pesan"),  # penolakan tidak diperiksa
        ("Harga cabai di Jakarta?", "select 1"),  # tidak menyebut nama lengkap, jadi tidak ada yang diwajibkan
    ],
)
def test_periksa_cakupan_meloloskan(pertanyaan, sql):
    periksa_cakupan(pertanyaan, sql, SAH)


def test_tanya_mengirim_pesan_entitas_ke_model(con):
    jawaban = iter([
        "```sql\nselect max(harga_rata2) from mart_harga_nasional where komoditas = 'Telur Ayam'\n```",
        "```sql\nselect max(harga_rata2) from mart_harga_nasional where komoditas = 'Telur Ayam Ras Segar'\n```",
    ])
    pesan_terkirim = []

    def llm_palsu(pesan):
        pesan_terkirim.append(pesan[-1]["content"])
        return Jawaban(next(jawaban), 0.1, None, None)

    h = tanya("harga telur?", con, llm=llm_palsu, skema="(skema)", entitas={"komoditas": {"Telur Ayam Ras Segar"}})
    assert h.error is None and h.percobaan == 2 and h.data.iloc[0, 0] == 29100
    assert "ganti dengan komoditas 'Telur Ayam Ras Segar'" in pesan_terkirim[1]


def test_tanya_menyertakan_daftar_kolom_saat_kolom_tidak_ada(con):
    jawaban = iter([
        "```sql\nselect harga from mart_harga_nasional\n```",
        "```sql\nselect max(harga_rata2) from mart_harga_nasional\n```",
    ])
    pesan_terkirim = []

    def llm_palsu(pesan):
        pesan_terkirim.append(pesan[-1]["content"])
        return Jawaban(next(jawaban), 0.1, None, None)

    tanya("harga?", con, llm=llm_palsu, skema="(skema)", entitas={})
    assert "mart_harga_nasional: tanggal, komoditas, harga_rata2" in pesan_terkirim[1]


# Narasi nyata dari qwen2.5:3b (laporan 27 Nov 2026) yang lolos cek_angka tetapi salah makna.
BUTIR = [
    Butir("Cabai Rawit Hijau", "perubahan", {"74.178", "71.783", "3,2"}, -1),
    Butir("Cabai Merah Besar", "perubahan", {"66.296", "63.494", "4,2"}, -1),
    Butir("Cabai Merah Keriting", "perubahan", {"82.911", "80.099", "3,4"}, -1),
    Butir("Bawang Merah Ukuran Sedang", "perubahan", {"38.771", "39.162", "1,0"}, 1),
    Butir("Cabai Rawit Hijau", "ketimpangan", {"4,5"}),
]


def test_cek_kaitan_lolos_untuk_kalimat_yang_benar():
    narasi = ("Kenaikan terbesar terjadi pada bawang merah ukuran sedang, naik 1,0% dari Rp38.771 menjadi Rp39.162. "
              "Cabai rawit hijau turun 3,2%. Ketimpangan tertinggi ada pada cabai rawit hijau, 4,5 kali lebih mahal.")
    assert cek_kaitan(narasi, BUTIR) == []


def test_cek_kaitan_menangkap_perubahan_yang_disebut_lonjakan():
    narasi = "Cabai rawit hijau meraih lonjakan terbesar, dengan lonjakan harga mencapai 3,2%."
    [m] = cek_kaitan(narasi, BUTIR)
    assert "perubahan" in m and "lonjakan" in m


def test_cek_kaitan_menangkap_angka_milik_komoditas_lain_dan_arah_terbalik():
    # 3,4% milik Cabai Merah Keriting, bukan Cabai Merah Besar
    assert cek_kaitan("Cabai merah besar turun sekitar 3,4%.", BUTIR)
    # 3,2% adalah penurunan
    assert "terbalik" in cek_kaitan("Cabai rawit hijau naik 3,2%.", BUTIR)[0]


def test_laporan_meminta_perbaikan_sekali_jika_kaitan_salah(monkeypatch):
    from radar.llm import laporan

    kosong = pd.DataFrame(columns=["komoditas", "kejadian", "provinsi", "naik_pct"])
    fakta = laporan.Fakta(
        akhir=date(2026, 11, 27),
        perubahan=pd.DataFrame({"komoditas": ["Cabai Rawit Hijau"], "minggu_lalu": [74178.0], "minggu_ini": [71783.0],
                                "ubah_pct": [-3.23]}),
        lonjakan_per_komoditas=kosong, lonjakan_terbesar=kosong,
        ketimpangan=pd.DataFrame({"komoditas": ["Cabai Rawit Hijau"], "rasio": [4.5]}),
    )
    monkeypatch.setattr(laporan, "hitung_fakta", lambda con, akhir=None: fakta)
    jawaban = iter([
        "Cabai rawit hijau melonjak 3,2% di atas median.",  # angka perubahan disebut lonjakan
        "Harga relatif stabil pekan ini.",
    ])
    pesan_terkirim = []

    def palsu(pesan):
        pesan_terkirim.append(pesan)
        return Jawaban(teks=next(jawaban), detik=0.1, token_masuk=10, token_keluar=10)

    teks, masalah = buat_laporan(None, llm=palsu, model="palsu")
    assert len(pesan_terkirim) == 2 and "masalah" in pesan_terkirim[1][-1]["content"]
    assert masalah == [] and "Harga relatif stabil" in teks
