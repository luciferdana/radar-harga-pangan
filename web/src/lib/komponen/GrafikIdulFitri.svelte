<script lang="ts">
  import * as Plot from '@observablehq/plot'
  import { mean, rollups } from 'd3'
  import type { IdulFitri } from '../api'
  import { persen } from '../format'
  import { gelap, warna } from '../tema.svelte'

  let { data }: { data: IdulFitri[] } = $props()

  let wadah = $state<HTMLElement>()
  let lebar = $state(0)

  const rata = $derived(
    rollups(
      data,
      (v) => ({ rata: mean(v, (d) => d.naik_pct) ?? 0, naik: v.filter((d) => d.naik_pct > 0).length, n: v.length }),
      (d) => d.kategori,
    )
      .map(([kategori, s]) => ({ kategori, ...s }))
      .sort((a, b) => b.rata - a.rata),
  )
  // Dua hal berbeda: kenaikan rata-rata terbesar, dan yang paling sering naik (proporsi tahun naik).
  const teratas = $derived(rata[0])
  const konsisten = $derived(rata.slice().sort((a, b) => b.naik / b.n - a.naik / a.n || b.rata - a.rata)[0])
  const cabai = $derived(rata.find((r) => r.kategori === 'Cabai Rawit'))

  $effect(() => {
    if (!wadah || !lebar || !rata.length) return
    gelap()
    const permukaan = warna('--permukaan')
    const plot = Plot.plot({
      width: lebar,
      height: rata.length * 34 + 50,
      marginLeft: lebar < 560 ? 96 : 120,
      marginRight: 16,
      style: { color: warna('--tinta-2'), background: 'transparent', fontSize: '12px', fontFamily: 'inherit' },
      x: { grid: true, label: null, tickSize: 0, tickFormat: (d: number) => (d > 0 ? '+' : '') + d + '%' },
      y: { domain: rata.map((r) => r.kategori), label: null, tickSize: 0 },
      marks: [
        Plot.ruleX([0], { stroke: warna('--sumbu') }),
        Plot.dot(data, {
          x: 'naik_pct', y: 'kategori', r: 4, fill: warna('--redup'), fillOpacity: 0.5,
          channels: { Tahun: 'tahun' },
          tip: { fill: permukaan, stroke: warna('--grid'), format: { x: (v: number) => persen(v), y: true, Tahun: (v: number) => String(v) } },
        }),
        Plot.dot(rata, { x: 'rata', y: 'kategori', r: 6, fill: warna('--seri'), stroke: permukaan, strokeWidth: 2 }),
      ],
    })
    plot.querySelectorAll("[aria-label='x-grid'] line").forEach((l) => l.setAttribute('stroke', warna('--grid')))
    wadah.replaceChildren(plot)
  })
</script>

{#if teratas && konsisten}
  <p class="temuan">
    Kenaikan rata-rata terbesar ada di <strong>{teratas.kategori.toLowerCase()}</strong> ({persen(teratas.rata)}, naik
    {teratas.naik} dari {teratas.n} tahun), dan yang paling konsisten naik adalah
    <strong>{konsisten.kategori.toLowerCase()}</strong> ({konsisten.naik} dari {konsisten.n} tahun).
    {#if cabai}
      Cabai rawit rata-ratanya {persen(cabai.rata)} dan hanya naik {cabai.naik} dari {cabai.n} tahun: kesimpulan dari satu
      tahun saja bisa terbalik.
    {/if}
  </p>
{/if}
<div class="legenda" aria-hidden="true">
  <span><i class="kunci titik abu"></i>Satu tahun</span>
  <span><i class="kunci titik"></i>Rata-rata 2020–2026</span>
</div>
<figure class="grafik" bind:this={wadah} bind:clientWidth={lebar} aria-label="Perubahan harga menjelang Idul Fitri per kategori"></figure>

<style>
  .temuan {
    margin: 0 0 18px;
    font-size: 16px;
    max-width: 640px;
  }
</style>
