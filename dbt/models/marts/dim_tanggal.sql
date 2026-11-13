with rentang as (
    select min(tanggal) as awal, max(tanggal) as akhir
    from {{ ref('stg_pihps__harga_harian') }}
),

kalender as (
    select cast(t as date) as tanggal
    from rentang, generate_series(awal, akhir, interval 1 day) as g(t)
),

idul_fitri as (
    select tanggal from {{ ref('hari_besar') }} where hari_besar = 'Idul Fitri'
)

select
    k.tanggal,
    year(k.tanggal)                          as tahun,
    month(k.tanggal)                         as bulan,
    strftime(k.tanggal, '%Y-%m')             as tahun_bulan,
    weekofyear(k.tanggal)                    as minggu_iso,
    isodow(k.tanggal)                        as hari_ke,      -- 1 = Senin
    isodow(k.tanggal) >= 6                   as akhir_pekan,
    hb.hari_besar,
    -- jarak ke Idul Fitri terdekat berikutnya, untuk analisis lonjakan jelang Lebaran
    (select min(f.tanggal) from idul_fitri f where f.tanggal >= k.tanggal) - k.tanggal
                                             as hari_menuju_idul_fitri
from kalender k
left join {{ ref('hari_besar') }} hb on hb.tanggal = k.tanggal
