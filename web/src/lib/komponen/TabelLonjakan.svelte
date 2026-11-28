<script lang="ts">
  import type { Lonjakan } from '../api'
  import { angka, persen, rp, tanggal } from '../format'
  import Segmen from './Segmen.svelte'

  let { semua, komoditas }: { semua: Lonjakan[]; komoditas: string } = $props()

  let lingkup = $state<'ini' | 'semua'>('ini')
  let batas = $state(12)

  const milik = $derived(semua.filter((l) => l.komoditas === komoditas))
  const baris = $derived(lingkup === 'semua' ? semua : milik)

  // Kembali ke 12 baris setiap kali komoditas atau lingkup berganti.
  $effect(() => {
    void komoditas
    void lingkup
    batas = 12
  })
</script>

<div class="atas">
  <p>
    <strong>{angka(semua.length)}</strong> lonjakan untuk semua komoditas, <strong>{angka(milik.length)}</strong> untuk
    {komoditas.toLowerCase()}.
  </p>
  <Segmen
    label="Lingkup lonjakan"
    bind:nilai={lingkup}
    pilihan={[{ nilai: 'ini', label: 'Komoditas ini' }, { nilai: 'semua', label: 'Semua' }]}
  />
</div>

<div class="gulir">
  <table class="tabel">
    {#if baris.length}
      <thead>
        <tr>
          <th>Tanggal</th><th>Provinsi</th>{#if lingkup === 'semua'}<th>Komoditas</th>{/if}
          <th class="n">Harga</th><th class="n">Median 28 hari</th><th class="n">Naik</th>
        </tr>
      </thead>
      <tbody>
        {#each baris.slice(0, batas) as l (l.tanggal + l.provinsi + l.komoditas)}
          <tr>
            <td class="tgl">{tanggal(l.tanggal)}</td>
            <td>{l.provinsi}</td>
            {#if lingkup === 'semua'}<td>{l.komoditas}</td>{/if}
            <td class="n">{rp(l.harga)}</td>
            <td class="n redup">{rp(l.median_28h)}</td>
            <td class="n naik">{persen(l.naik_pct)}</td>
          </tr>
        {/each}
      </tbody>
    {:else}
      <tbody><tr><td class="redup">Tidak ada lonjakan {komoditas.toLowerCase()} dalam 30 hari terakhir.</td></tr></tbody>
    {/if}
  </table>
</div>

{#if baris.length > batas}
  <button type="button" class="lagi" onclick={() => (batas = Infinity)}>Tampilkan semua ({angka(baris.length)})</button>
{/if}

<style>
  .atas {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
  }
  .atas p {
    margin: 0;
    color: var(--tinta-2);
  }
  .atas strong {
    color: var(--tinta);
  }
  .tgl {
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .lagi {
    margin-top: 12px;
    border: 1px solid var(--garis);
    background: var(--permukaan);
    border-radius: 6px;
    padding: 7px 14px;
    cursor: pointer;
    font-size: 14px;
  }
  .lagi:hover {
    border-color: var(--sumbu);
  }
</style>
