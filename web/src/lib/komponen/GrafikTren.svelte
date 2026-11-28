<script lang="ts">
  import * as Plot from '@observablehq/plot'
  import type { TitikTren } from '../api'
  import { BULAN, rp, ringkasRp } from '../format'
  import { gelap, warna } from '../tema.svelte'

  let { data, satuan }: { data: TitikTren[]; satuan: string } = $props()

  let wadah = $state<HTMLElement>()
  let lebar = $state(0)

  const titik = $derived(data.map((d) => ({ ...d, minggu: new Date(d.minggu + 'T00:00:00Z') })))
  const tglPanjang = (d: Date) => `${d.getUTCDate()} ${BULAN[d.getUTCMonth()]} ${d.getUTCFullYear()}`
  const tglSumbu = (d: Date) =>
    d.getUTCMonth() === 0 ? String(d.getUTCFullYear()) : `${BULAN[d.getUTCMonth()]} ${String(d.getUTCFullYear()).slice(2)}`

  // Digambar ulang saat data, lebar wadah, atau tema berubah (warna diambil dari variabel CSS).
  $effect(() => {
    if (!wadah || !lebar || !titik.length) return
    gelap()
    const seri = warna('--seri')
    const permukaan = warna('--permukaan')
    const plot = Plot.plot({
      width: lebar,
      height: lebar < 560 ? 260 : 340,
      marginLeft: 48,
      marginRight: 12,
      style: { color: warna('--tinta-2'), background: 'transparent', fontSize: '12px', fontFamily: 'inherit' },
      x: { type: 'utc', label: null, ticks: Math.max(3, Math.floor(lebar / 110)), tickFormat: tglSumbu },
      y: { grid: true, label: `Rp/${satuan}`, tickFormat: ringkasRp, tickSize: 0, zero: false, nice: true },
      marks: [
        Plot.areaY(titik, { x: 'minggu', y1: 'termurah', y2: 'termahal', fill: seri, fillOpacity: 0.12, curve: 'monotone-x' }),
        Plot.lineY(titik, { x: 'minggu', y: 'rata2', stroke: seri, strokeWidth: 2, curve: 'monotone-x' }),
        Plot.text(titik.slice(-1), {
          x: 'minggu', y: 'rata2', text: (d) => rp(d.rata2), dx: -6, dy: -12, textAnchor: 'end',
          fill: warna('--tinta'), fontWeight: 600,
        }),
        Plot.ruleX(titik, Plot.pointerX({ x: 'minggu', stroke: warna('--sumbu') })),
        Plot.dot(titik, Plot.pointerX({ x: 'minggu', y: 'rata2', r: 4.5, fill: seri, stroke: permukaan, strokeWidth: 2 })),
        Plot.tip(titik, Plot.pointerX({
          x: 'minggu', y: 'rata2', fill: permukaan, stroke: warna('--grid'),
          title: (d) =>
            `Minggu ${tglPanjang(d.minggu)}\nRata-rata nasional  ${rp(d.rata2)}\nTermurah  ${rp(d.termurah)}\nTermahal  ${rp(d.termahal)}`,
        })),
      ],
    })
    plot.querySelectorAll("[aria-label='y-grid'] line").forEach((l) => l.setAttribute('stroke', warna('--grid')))
    wadah.replaceChildren(plot)
  })
</script>

<div class="legenda" aria-hidden="true">
  <span><i class="kunci garis"></i>Rata-rata nasional (mingguan)</span>
  <span><i class="kunci pita"></i>Rentang provinsi termurah–termahal</span>
</div>
<figure class="grafik" bind:this={wadah} bind:clientWidth={lebar} aria-label="Grafik harga nasional mingguan"></figure>

<style>
  figure {
    min-height: 260px;
  }
</style>
