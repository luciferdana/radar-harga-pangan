-- Kelengkapan: pada 30 hari terakhir data, provinsi yang lebih dari 20% harganya kosong.
{{ config(severity='warn') }}

with akhir as (select max(tanggal) as t from {{ ref('fct_harga_harian') }})

select
    province_id,
    count(*)                                    as baris,
    count(*) - count(harga)                     as kosong,
    round(100.0 * (count(*) - count(harga)) / count(*), 1) as kosong_pct
from {{ ref('fct_harga_harian') }}, akhir
where tanggal > akhir.t - interval 30 days
group by province_id
having (count(*) - count(harga)) > 0.2 * count(*)
