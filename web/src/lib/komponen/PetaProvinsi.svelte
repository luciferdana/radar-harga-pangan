<script lang="ts">
  import { lab, scaleQuantile } from 'd3'
  import type { HargaProvinsi } from '../api'
  import { arah, persen, ringkasRp, rp, tanggal } from '../format'
  import { gelap, warna } from '../tema.svelte'
  import { sembunyikan, tampilkan, type IsiTip } from '../tip.svelte'

  let { data, komoditas }: { data: HargaProvinsi[]; komoditas: string } = $props()

  // Peta kotak: letak kasar tiap provinsi (kolom, baris) dari barat ke timur. Bukan peta akurat, tetapi cukup
  // untuk melihat pola barat-timur yang sering muncul pada harga pangan, tanpa file batas wilayah yang berat.
  const PETA: Record<string, [number, number, string]> = {
    Aceh: [0, 0, 'ACEH'], 'Sumatera Utara': [1, 1, 'SUMUT'], Riau: [2, 1, 'RIAU'], 'Kepulauan Riau': [3, 1, 'KEPRI'],
    'Sumatera Barat': [1, 2, 'SUMBAR'], Jambi: [2, 2, 'JAMBI'], Bengkulu: [1, 3, 'BKL'], 'Sumatera Selatan': [2, 3, 'SUMSEL'],
    'Kepulauan Bangka Belitung': [3, 3, 'BABEL'], Lampung: [2, 4, 'LPG'], 'DKI Jakarta': [4, 4, 'DKI'], Banten: [3, 5, 'BTN'],
    'Jawa Barat': [4, 5, 'JABAR'], 'Jawa Tengah': [5, 5, 'JATENG'], 'DI Yogyakarta': [5, 6, 'DIY'], 'Jawa Timur': [6, 5, 'JATIM'],
    Bali: [7, 5, 'BALI'], 'Nusa Tenggara Barat': [8, 5, 'NTB'], 'Nusa Tenggara Timur': [9, 5, 'NTT'],
    'Kalimantan Barat': [5, 2, 'KALBAR'], 'Kalimantan Tengah': [6, 2, 'KALTENG'], 'Kalimantan Timur': [7, 2, 'KALTIM'],
    'Kalimantan Utara': [7, 1, 'KALTARA'], 'Kalimantan Selatan': [6, 3, 'KALSEL'],
    Gorontalo: [9, 1, 'GTLO'], 'Sulawesi Utara': [10, 1, 'SULUT'], 'Sulawesi Tengah': [9, 2, 'SULTENG'],
    'Sulawesi Barat': [8, 3, 'SULBAR'], 'Sulawesi Selatan': [8, 4, 'SULSEL'], 'Sulawesi Tenggara': [9, 4, 'SULTRA'],
    'Maluku Utara': [11, 1, 'MALUT'], Maluku: [11, 3, 'MALUKU'], 'Papua Barat': [12, 2, 'PABAR'], Papua: [13, 2, 'PAPUA'],
  }
  const UK = 56
  const JARAK = 2

  const perProv = $derived(new Map(data.map((d) => [d.provinsi, d])))

  // Lima kelas kuantil (masing-masing sekitar 7 provinsi), karena harga timur sering jauh di atas yang lain.
  const warnaKelas = $derived.by(() => {
    gelap()
    return [1, 2, 3, 4, 5].map((i) => warna(`--seq-${i}`))
  })
  const skala = $derived(scaleQuantile(data.map((d) => d.harga), warnaKelas))
  const batas = $derived([Math.min(...data.map((d) => d.harga)), ...skala.quantiles(), Math.max(...data.map((d) => d.harga))])

  // Teks di dalam kotak: hitam atau putih menurut terang-gelap warna kotak, bukan warna data.
  const tintaDi = (isi: string) => (lab(isi).l > 60 ? '#0b0b0b' : '#ffffff')

  const kotak = $derived.by(() => {
    gelap()
    const kosong = warna('--kosong')
    const redup = warna('--redup')
    return Object.entries(PETA).map(([provinsi, [k, b, singkat]]) => {
      const d = perProv.get(provinsi)
      const isi = d ? skala(d.harga) : kosong
      return { provinsi, singkat, d, isi, tinta: d ? tintaDi(isi) : redup, x: k * (UK + JARAK), y: b * (UK + JARAK) }
    })
  })

  const tidakLapor = $derived(Object.keys(PETA).filter((p) => !perProv.has(p)))
  const urut = $derived(data.slice().sort((a, b) => b.harga - a.harga))

  function isiTip(provinsi: string, d: HargaProvinsi | undefined): IsiTip {
    return d
      ? { judul: provinsi, baris: [['Harga', rp(d.harga)], ['Dibanding 30 hari lalu', persen(d.ubah_30)], ['Laporan terakhir', tanggal(d.tanggal)]] }
      : { judul: provinsi, baris: [], catatan: 'Tidak melapor dalam 14 hari terakhir' }
  }
</script>

<div class="skala" aria-hidden="true">
  {#each warnaKelas as w, i (i)}
    <span><i style:background={w}></i>{ringkasRp(batas[i])}–{ringkasRp(batas[i + 1])}</span>
  {/each}
  <span class="kosong"><i></i>tidak melapor</span>
</div>

<figure class="gulir">
  <svg viewBox="0 0 {14 * (UK + JARAK)} {7 * (UK + JARAK)}" role="img" aria-label="Peta kotak harga {komoditas} per provinsi">
    {#each kotak as t (t.provinsi)}
      <g
        class="kotak"
        role="button"
        tabindex="0"
        transform="translate({t.x},{t.y})"
        aria-label="{t.provinsi}: {t.d ? rp(t.d.harga) : 'tidak melapor'}"
        onpointermove={(e) => tampilkan(isiTip(t.provinsi, t.d), e.clientX, e.clientY)}
        onpointerleave={sembunyikan}
        onfocus={(e) => {
          const r = (e.currentTarget as Element).getBoundingClientRect()
          tampilkan(isiTip(t.provinsi, t.d), r.right, r.top)
        }}
        onblur={sembunyikan}
      >
        <rect width={UK} height={UK} rx="4" fill={t.isi} />
        <text x="6" y="15" fill={t.tinta}>{t.singkat}</text>
        <text x="6" y={UK - 8} fill={t.tinta} class="harga">{t.d ? ringkasRp(t.d.harga) : '–'}</text>
      </g>
    {/each}
  </svg>
</figure>

{#if tidakLapor.length}
  <p class="catatan">{tidakLapor.length} provinsi tidak melapor dalam 14 hari terakhir: {tidakLapor.join(', ')}.</p>
{/if}

<details>
  <summary>Lihat sebagai tabel</summary>
  <div class="gulir">
    <table class="tabel">
      <thead>
        <tr><th>Provinsi</th><th>Wilayah</th><th class="n">Harga</th><th class="n">30 hari</th><th class="n">Laporan terakhir</th></tr>
      </thead>
      <tbody>
        {#each urut as d (d.provinsi)}
          <tr>
            <td>{d.provinsi}</td>
            <td class="redup">{d.wilayah}</td>
            <td class="n">{rp(d.harga)}</td>
            <td class="n {arah(d.ubah_30)}">{persen(d.ubah_30)}</td>
            <td class="n redup">{tanggal(d.tanggal)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
</details>

<style>
  .skala {
    display: flex;
    flex-wrap: wrap;
    align-items: start;
    gap: 6px 2px;
    font-size: 12px;
    color: var(--tinta-2);
    margin-bottom: 12px;
  }
  .skala span {
    display: grid;
    gap: 4px;
    min-width: 72px;
  }
  .skala i {
    height: 8px;
    border-radius: 2px;
  }
  .skala .kosong {
    margin-left: 12px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }
  .skala .kosong i {
    width: 10px;
    height: 10px;
    background: var(--kosong);
    border: 1px solid var(--garis);
  }
  figure {
    margin: 0;
  }
  /* Di layar sempit kotak tetap terbaca: peta tidak mengecil di bawah 600px dan bisa digeser ke samping. */
  svg {
    display: block;
    width: 100%;
    min-width: 600px;
    height: auto;
  }
  .kotak {
    cursor: pointer;
    outline: none;
  }
  .kotak:hover rect,
  .kotak:focus-visible rect {
    stroke: var(--tinta);
    stroke-width: 2;
  }
  text {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.02em;
    pointer-events: none;
  }
  text.harga {
    font-weight: 500;
  }
  .catatan {
    font-size: 13px;
    color: var(--redup);
    margin: 8px 0 0;
  }
  details {
    margin-top: 20px;
  }
  summary {
    cursor: pointer;
    font-size: 14px;
    color: var(--tinta-2);
  }
  details[open] summary {
    margin-bottom: 8px;
  }
</style>
