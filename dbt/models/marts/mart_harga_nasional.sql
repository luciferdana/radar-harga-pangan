-- Ringkasan nasional per hari per komoditas: rata-rata, termurah, termahal,
-- dan selisih antarprovinsi (seberapa timpang harga di Indonesia).
select
    f.tanggal,
    k.kategori,
    k.komoditas,
    k.satuan,
    count(f.harga)                          as jumlah_provinsi_lapor,
    round(avg(f.harga))::integer            as harga_rata2,
    min(f.harga)                            as harga_termurah,
    arg_min(p.provinsi, f.harga)            as provinsi_termurah,
    max(f.harga)                            as harga_termahal,
    arg_max(p.provinsi, f.harga)            as provinsi_termahal,
    round(max(f.harga) / min(f.harga), 2)   as rasio_termahal_termurah
from {{ ref('fct_harga_harian') }} f
join {{ ref('dim_komoditas') }} k using (komoditas_key)
join {{ ref('dim_provinsi') }}  p using (province_id)
where f.harga is not null
group by all
