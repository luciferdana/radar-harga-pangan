<script lang="ts">
  import { tip, sembunyikan } from '../tip.svelte'

  let el = $state<HTMLDivElement>()
  let pos = $state({ left: 0, top: 0 })

  // Geser tooltip supaya tidak keluar layar.
  $effect(() => {
    if (!tip.isi || !el) return
    const r = el.getBoundingClientRect()
    let x = tip.x + 14
    let y = tip.y + 14
    if (x + r.width > innerWidth - 8) x = tip.x - r.width - 14
    if (y + r.height > innerHeight - 8) y = tip.y - r.height - 14
    pos = { left: Math.max(8, x), top: Math.max(8, y) }
  })
</script>

<svelte:window onscroll={sembunyikan} />

{#if tip.isi}
  <div class="tip" role="status" bind:this={el} style:left="{pos.left}px" style:top="{pos.top}px">
    <b>{tip.isi.judul}</b>
    {#each tip.isi.baris as [label, nilai] (label)}
      <div class="baris"><span>{label}</span><span>{nilai}</span></div>
    {/each}
    {#if tip.isi.catatan}<p>{tip.isi.catatan}</p>{/if}
  </div>
{/if}

<style>
  .tip {
    position: fixed;
    z-index: 20;
    pointer-events: none;
    min-width: 170px;
    max-width: 260px;
    padding: 10px 12px;
    border-radius: 8px;
    background: var(--permukaan);
    color: var(--tinta);
    border: 1px solid var(--garis);
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.12);
    font-size: 13px;
    line-height: 1.45;
  }
  b {
    display: block;
    font-size: 14px;
    margin-bottom: 2px;
  }
  .baris {
    display: flex;
    justify-content: space-between;
    gap: 16px;
  }
  .baris span:first-child {
    color: var(--tinta-2);
  }
  .baris span:last-child {
    font-variant-numeric: tabular-nums;
    font-weight: 600;
  }
  p {
    margin: 2px 0 0;
    color: var(--tinta-2);
  }
</style>
