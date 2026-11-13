-- Lapisan staging: hanya penamaan & tipe data, tanpa logika bisnis.
select
    cast(tanggal as date)        as tanggal,
    cast(province_id as integer) as province_id,
    trim(provinsi)               as provinsi,
    kategori,
    komoditas,
    is_kategori,
    cast(harga as integer)       as harga
from {{ source('pihps', 'harga_harian') }}
