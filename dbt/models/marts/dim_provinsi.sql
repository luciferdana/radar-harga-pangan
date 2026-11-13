select
    s.province_id,
    -- ambil nama terbaru kalau sumber pernah mengganti ejaan
    arg_max(s.provinsi, s.tanggal) as provinsi,
    w.wilayah
from {{ ref('stg_pihps__harga_harian') }} s
left join {{ ref('provinsi_wilayah') }} w using (province_id)
group by s.province_id, w.wilayah
