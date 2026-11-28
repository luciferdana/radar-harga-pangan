<script lang="ts">
  import type { Komoditas } from '../api'
  import { arah, persen, rp } from '../format'
  import Spark from './Spark.svelte'

  let { daftar, terpilih, onpilih }: { daftar: Komoditas[]; terpilih: string; onpilih: (k: string) => void } = $props()

  type Kolom = 'ubah_7' | 'ubah_30' | 'ubah_365'
  const KOLOM: [Kolom, string][] = [['ubah_7', '7 hari'], ['ubah_30', '30 hari'], ['ubah_365', '1 tahun']]

  // Tanpa urutan: dikelompokkan per kategori. Klik judul kolom untuk mengurutkan dari kenaikan terbesar.
  let urut = $state<Kolom | null>(null)

  const baris = $derived.by(() => {
    if (urut) {
      const u = urut
      return daftar.slice().sort((a, b) => (b[u] ?? -Infinity) - (a[u] ?? -Infinity)).map((k) => ({ k, kategoriBaru: false }))
    }
    return daftar.map((k, i) => ({ k, kategoriBaru: i === 0 || daftar[i - 1].kategori !== k.kategori }))
  })
</script>

<div class="gulir">
  <table class="tabel">
    <thead>
      <tr>
        <th>Komoditas</th>
        <th class="n">Harga</th>
        {#each KOLOM as [kunci, label] (kunci)}
          <th class="n" aria-sort={urut === kunci ? 'descending' : undefined}>
            <button type="button" onclick={() => (urut = urut === kunci ? null : kunci)}>
              {label}{urut === kunci ? ' ↓' : ''}
            </button>
          </th>
        {/each}
        <th>90 hari terakhir</th>
      </tr>
    </thead>
    <tbody>
      {#each baris as { k, kategoriBaru } (k.komoditas)}
        {#if kategoriBaru}
          <tr class="kategori"><td colspan="6">{k.kategori}</td></tr>
        {/if}
        <tr class:aktif={k.komoditas === terpilih}>
          <td><button type="button" class="nama" onclick={() => onpilih(k.komoditas)}>{k.komoditas}</button></td>
          <td class="n">{rp(k.harga)}<span class="redup">/{k.satuan}</span></td>
          {#each KOLOM as [kunci] (kunci)}
            <td class="n {arah(k[kunci])}">{persen(k[kunci])}</td>
          {/each}
          <td><Spark nilai={k.spark} /></td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  tr.kategori td {
    padding-top: 18px;
    font-size: 12px;
    color: var(--redup);
    border-bottom: 1px solid var(--sumbu);
  }
  tr.aktif td {
    background: var(--sorot);
  }
  th button {
    border: 0;
    background: none;
    padding: 0;
    cursor: pointer;
    font: inherit;
    color: inherit;
  }
  th button:hover,
  th[aria-sort] button {
    color: var(--tinta);
  }
  th[aria-sort] button {
    font-weight: 600;
  }
  .nama {
    border: 0;
    background: none;
    padding: 0;
    cursor: pointer;
    text-align: left;
    font-weight: 500;
    text-decoration: underline;
    text-decoration-color: var(--sumbu);
    text-underline-offset: 3px;
  }
  .nama:hover {
    text-decoration-color: currentColor;
  }
</style>
