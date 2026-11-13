-- Rata-rata rasio harga provinsi termahal / termurah per komoditas, setahun terakhir data.
select
    komoditas,
    round(avg(rasio_termahal_termurah), 2) as rata2_rasio,
    mode(provinsi_termahal)                as paling_sering_termahal,
    mode(provinsi_termurah)                as paling_sering_termurah
from {{ ref('mart_harga_nasional') }}
where tanggal > (select max(tanggal) from {{ ref('mart_harga_nasional') }}) - interval 365 days
  and jumlah_provinsi_lapor >= 30
group by komoditas
order by rata2_rasio desc
