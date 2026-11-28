<script lang="ts">
  import type { Snippet } from 'svelte'

  let { id, judul, keterangan, children }: { id: string; judul: string; keterangan?: string; children: Snippet } = $props()
</script>

<section class="bagian" aria-labelledby="{id}-judul" {id}>
  <header>
    <h2 id="{id}-judul">{judul}</h2>
    {#if keterangan}<p>{keterangan}</p>{/if}
  </header>
  <div class="isi">{@render children()}</div>
</section>

<style>
  /* Judul bagian di kolom kiri, isi di kanan; menumpuk di layar sempit. */
  .bagian {
    display: grid;
    grid-template-columns: 240px minmax(0, 1fr);
    gap: 16px 48px;
    padding: 40px 0;
    border-bottom: 1px solid var(--garis);
    scroll-margin-top: 72px;
  }
  h2 {
    font-size: 17px;
    margin: 0 0 8px;
    letter-spacing: -0.01em;
  }
  header p {
    margin: 0;
    color: var(--tinta-2);
    font-size: 14px;
  }
  .isi {
    min-width: 0;
  }
  @media (max-width: 960px) {
    .bagian {
      grid-template-columns: minmax(0, 1fr);
      padding: 32px 0;
    }
  }
</style>
