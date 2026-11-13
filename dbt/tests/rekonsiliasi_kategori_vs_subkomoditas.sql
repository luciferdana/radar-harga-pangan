-- Rekonsiliasi: harga baris kategori seharusnya mendekati rata-rata subkomoditasnya.
-- Temuan: PIHPS tidak selalu konsisten (bahkan untuk kategori dengan satu subkomoditas),
-- jadi tes ini "warn" — dicatat & dipantau, bukan menghentikan pipeline.
-- Karena itu fakta hanya memakai subkomoditas; kategori dihitung ulang dari sana.
{{ config(severity='warn') }}

with sub as (
    select tanggal, province_id, kategori, avg(harga) as rata2_sub
    from {{ ref('stg_pihps__harga_harian') }}
    where not is_kategori and harga is not null
    group by all
),

kat as (
    select tanggal, province_id, kategori, harga
    from {{ ref('stg_pihps__harga_harian') }}
    where is_kategori and harga is not null
)

select
    kat.tanggal, kat.province_id, kat.kategori,
    kat.harga as harga_kategori,
    round(sub.rata2_sub) as rata2_subkomoditas,
    round(100.0 * abs(kat.harga - sub.rata2_sub) / kat.harga, 1) as selisih_pct
from kat
join sub using (tanggal, province_id, kategori)
where abs(kat.harga - sub.rata2_sub) > kat.harga * 0.05
