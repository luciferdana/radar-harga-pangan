-- Seberapa naik harga menjelang Idul Fitri?
-- Bandingkan rata-rata harga 1–14 hari sebelum Idul Fitri dengan 45–90 hari sebelumnya
-- (periode "normal" di tahun yang sama), per kategori per tahun, lalu ringkas lintas tahun.
-- Jalankan: dbt compile --profiles-dir . lalu eksekusi SQL di target/compiled/.

with per_tahun as (
    select
        t.tahun,
        k.kategori,
        avg(case when t.hari_menuju_idul_fitri between 1 and 14 then f.harga end)  as rata2_jelang,
        avg(case when t.hari_menuju_idul_fitri between 45 and 90 then f.harga end) as rata2_normal
    from {{ ref('fct_harga_harian') }} f
    join {{ ref('dim_tanggal') }}   t using (tanggal)
    join {{ ref('dim_komoditas') }} k using (komoditas_key)
    group by all
)

select
    kategori,
    count(*)                                                as jumlah_tahun,
    round(avg(100 * (rata2_jelang / rata2_normal - 1)), 1)  as rata2_naik_pct,
    round(min(100 * (rata2_jelang / rata2_normal - 1)), 1)  as terendah_pct,
    round(max(100 * (rata2_jelang / rata2_normal - 1)), 1)  as tertinggi_pct,
    sum((rata2_jelang > rata2_normal)::int)                 as tahun_naik
from per_tahun
where rata2_jelang is not null and rata2_normal is not null
group by kategori
order by rata2_naik_pct desc
