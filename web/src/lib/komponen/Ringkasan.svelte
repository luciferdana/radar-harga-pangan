<script lang="ts">
  import TrendingUp from '@lucide/svelte/icons/trending-up'
  import TrendingDown from '@lucide/svelte/icons/trending-down'
  import Minus from '@lucide/svelte/icons/minus'
  import type { Komoditas } from '../api'
  import { arah, persen, rp, tanggal } from '../format'

  let { k, jumlahProvinsi }: { k: Komoditas; jumlahProvinsi: number } = $props()

  const perubahan = $derived([
    { label: '7 hari', nilai: k.ubah_7 },
    { label: '30 hari', nilai: k.ubah_30 },
    { label: '1 tahun', nilai: k.ubah_365 },
  ])
</script>

<div class="angka">
  <div class="hero">
    <span class="label">{k.komoditas}, rata-rata nasional</span>
    <strong>{rp(k.harga)}</strong>
    <span class="sub">per {k.satuan} · {tanggal(k.tanggal)} · {k.n_lapor} dari {jumlahProvinsi} provinsi melapor</span>
  </div>

  <div class="kolom-ubah">
  <p class="judul-ubah">Perubahan dibanding</p>
  <dl class="ubah">
    {#each perubahan as p (p.label)}
      {@const a = arah(p.nilai)}
      <div>
        <dt>{p.label} lalu</dt>
        <dd class="delta {a}">
          {#if a === 'naik'}<TrendingUp size={18} aria-hidden="true" />{:else if a === 'turun'}<TrendingDown
              size={18}
              aria-hidden="true"
            />{:else}<Minus size={18} aria-hidden="true" />{/if}
          {persen(p.nilai)}
        </dd>
      </div>
    {/each}
  </dl>
  </div>

  <dl class="ekstrem">
    <div><dt>Termurah</dt><dd>{rp(k.harga_termurah)}<small>{k.provinsi_termurah}</small></dd></div>
    <div><dt>Termahal</dt><dd>{rp(k.harga_termahal)}<small>{k.provinsi_termahal}</small></dd></div>
    <div>
      <dt>Termahal dibanding termurah</dt>
      <dd>{k.rasio.toLocaleString('id-ID', { maximumFractionDigits: 2 })}×<small>selisih antarprovinsi</small></dd>
    </div>
  </dl>
</div>

<style>
  .angka {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 20px 40px;
    align-items: start;
    margin-bottom: 24px;
  }
  .hero {
    display: grid;
    gap: 2px;
  }
  .label {
    font-size: 13px;
    color: var(--redup);
  }
  strong {
    font-size: clamp(40px, 6vw, 56px);
    line-height: 1;
    font-weight: 650;
    letter-spacing: -0.03em;
  }
  .sub {
    color: var(--tinta-2);
    font-size: 14px;
    margin-top: 6px;
  }
  dl {
    display: grid;
    gap: 10px 24px;
    margin: 0;
  }
  .ubah {
    grid-template-columns: repeat(3, minmax(0, max-content));
  }
  .kolom-ubah {
    justify-self: end;
  }
  .judul-ubah {
    margin: 0 0 8px;
    font-size: 12px;
    color: var(--redup);
    border-bottom: 1px solid var(--garis);
    padding-bottom: 6px;
  }
  .ekstrem {
    grid-column: 1 / -1;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    padding-top: 16px;
    border-top: 1px solid var(--garis);
  }
  dl div {
    display: grid;
    gap: 2px;
  }
  dt {
    font-size: 12px;
    color: var(--redup);
  }
  dd {
    margin: 0;
    font-weight: 600;
    font-size: 15px;
  }
  dd small {
    display: block;
    font-weight: 400;
    color: var(--tinta-2);
    font-size: 13px;
  }
  .delta {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 20px;
  }
  .delta.naik {
    color: var(--naik);
  }
  .delta.turun {
    color: var(--turun);
  }
  .delta.datar {
    color: var(--tinta-2);
  }
  @media (max-width: 600px) {
    .angka {
      grid-template-columns: minmax(0, 1fr);
    }
    .kolom-ubah {
      justify-self: stretch;
    }
    .ubah {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .ekstrem {
      grid-template-columns: minmax(0, 1fr);
    }
    .delta {
      font-size: 17px;
    }
  }
</style>
