-- Deteksi lonjakan: harga hari ini dibanding median 28 hari sebelumnya
-- di provinsi & komoditas yang sama. Median dipakai (bukan rata-rata)
-- supaya satu hari aneh di masa lalu tidak menggeser patokan.
{% set ambang_pct = 25 %}

with dasar as (
    select
        f.tanggal,
        f.province_id,
        f.komoditas_key,
        f.harga,
        median(f.harga) over (
            partition by f.province_id, f.komoditas_key
            order by f.tanggal
            range between interval 28 days preceding and interval 1 day preceding
        ) as median_28h,
        count(f.harga) over (
            partition by f.province_id, f.komoditas_key
            order by f.tanggal
            range between interval 28 days preceding and interval 1 day preceding
        ) as n_28h
    from {{ ref('fct_harga_harian') }} f
    where f.harga is not null
)

select
    d.tanggal,
    p.provinsi,
    p.wilayah,
    k.kategori,
    k.komoditas,
    d.harga,
    d.median_28h::integer                                   as median_28h,
    round(100.0 * (d.harga - d.median_28h) / d.median_28h, 1) as naik_pct,
    t.hari_menuju_idul_fitri
from dasar d
join {{ ref('dim_provinsi') }}  p using (province_id)
join {{ ref('dim_komoditas') }} k using (komoditas_key)
join {{ ref('dim_tanggal') }}   t using (tanggal)
where d.n_28h >= 10                       -- patokan butuh cukup data
  and d.harga >= d.median_28h * (1 + {{ ambang_pct }} / 100.0)
