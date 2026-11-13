-- Hanya subkomoditas (level 2). Baris kategori (level 1) tidak dijadikan fakta
-- supaya agregasi tidak menghitung harga yang sama dua kali.
select distinct
    md5(komoditas) as komoditas_key,
    komoditas,
    kategori,
    case when kategori = 'Minyak Goreng' then 'liter' else 'kg' end as satuan
from {{ ref('stg_pihps__harga_harian') }}
where not is_kategori
