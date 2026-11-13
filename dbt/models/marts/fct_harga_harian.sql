-- Grain: satu baris per tanggal x provinsi x subkomoditas.
-- harga boleh NULL (pasar tidak melapor); jangan diisi 0.
with harga as (
    select
        tanggal,
        province_id,
        md5(komoditas) as komoditas_key,
        harga
    from {{ ref('stg_pihps__harga_harian') }}
    where not is_kategori
),

dengan_lag as (
    select
        *,
        -- harga laporan sebelumnya yang tidak kosong
        lag(harga ignore nulls) over (
            partition by province_id, komoditas_key order by tanggal
        ) as harga_sebelumnya
    from harga
)

select
    tanggal,
    province_id,
    komoditas_key,
    harga,
    harga_sebelumnya,
    round(100.0 * (harga - harga_sebelumnya) / nullif(harga_sebelumnya, 0), 2) as perubahan_pct
from dengan_lag
