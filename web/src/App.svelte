<script lang="ts">
  import { api, type HargaProvinsi, type IdulFitri, type Komoditas, type Lonjakan, type Meta, type TitikTren } from './lib/api'
  import { angka, tanggal } from './lib/format'
  import Bagian from './lib/komponen/Bagian.svelte'
  import GrafikIdulFitri from './lib/komponen/GrafikIdulFitri.svelte'
  import GrafikTren from './lib/komponen/GrafikTren.svelte'
  import Kepala from './lib/komponen/Kepala.svelte'
  import PapanKomoditas from './lib/komponen/PapanKomoditas.svelte'
  import PetaProvinsi from './lib/komponen/PetaProvinsi.svelte'
  import Ringkasan from './lib/komponen/Ringkasan.svelte'
  import Segmen from './lib/komponen/Segmen.svelte'
  import TabelLonjakan from './lib/komponen/TabelLonjakan.svelte'
  import Tip from './lib/komponen/Tip.svelte'

  const BAWAAN = 'Cabai Rawit Merah'

  let meta = $state<Meta>()
  let daftar = $state<Komoditas[]>([])
  let lonjakan = $state<Lonjakan[]>([])
  let idul = $state<IdulFitri[]>([])
  let galat = $state<string>()

  let komoditas = $state(decodeURIComponent(location.hash.slice(1)) || BAWAAN)
  let tahun = $state(3)
  let tren = $state<TitikTren[]>([])
  let provinsi = $state<HargaProvinsi[]>([])

  const terpilih = $derived(daftar.find((k) => k.komoditas === komoditas))
  const perKategori = $derived(
    daftar.reduce<Record<string, Komoditas[]>>((acc, k) => ((acc[k.kategori] ??= []).push(k), acc), {}),
  )

  // Data yang tidak bergantung pada komoditas: dimuat sekali.
  Promise.all([api.meta(), api.komoditas(), api.lonjakan(30), api.idulFitri()])
    .then(([m, k, l, i]) => {
      meta = m
      daftar = k
      lonjakan = l
      idul = i
      if (!k.some((x) => x.komoditas === komoditas)) komoditas = BAWAAN
    })
    .catch((e: Error) => (galat = e.message))

  // Data per komoditas. Nomor permintaan mencegah respons lama menimpa yang baru saat pengguna cepat berganti pilihan.
  let nomor = 0
  $effect(() => {
    const k = komoditas
    const t = tahun
    if (!daftar.length) return
    const ini = ++nomor
    Promise.all([api.tren(k, t), api.provinsi(k)])
      .then(([tr, pr]) => {
        if (ini !== nomor) return
        tren = tr
        provinsi = pr
      })
      .catch((e: Error) => (galat = e.message))
  })

  $effect(() => {
    history.replaceState(null, '', '#' + encodeURIComponent(komoditas))
  })

  // Tautan #nama-komoditas yang dibuka saat halaman sudah terbuka juga mengganti pilihan.
  $effect(() => {
    const ikutiHash = () => {
      const k = decodeURIComponent(location.hash.slice(1))
      if (daftar.some((x) => x.komoditas === k)) komoditas = k
    }
    addEventListener('hashchange', ikutiHash)
    return () => removeEventListener('hashchange', ikutiHash)
  })

  function pilih(k: string) {
    komoditas = k
    document.getElementById('kontrol')?.scrollIntoView({ behavior: 'smooth' })
  }
</script>

<Kepala />

<main class="wrap">
  <section class="judul">
    <h1>Harga pangan harian di 34 provinsi</h1>
    <p class="lead">
      Rata-rata harga pasar tradisional dari PIHPS Bank Indonesia{#if meta}, {tanggal(meta.tanggal_awal)} sampai {tanggal(meta.tanggal_akhir)}.
        {angka(meta.jumlah_baris)} baris harga harian per provinsi dan komoditas.{:else}.{/if}
    </p>
  </section>

  {#if galat}
    <p class="galat" role="alert">Data gagal dimuat: {galat}</p>
  {/if}

  <div class="kontrol" id="kontrol">
    <label>
      <span>Komoditas</span>
      <select bind:value={komoditas} disabled={!daftar.length}>
        {#each Object.entries(perKategori) as [kategori, isi] (kategori)}
          <optgroup label={kategori}>
            {#each isi as k (k.komoditas)}<option value={k.komoditas}>{k.komoditas}</option>{/each}
          </optgroup>
        {/each}
      </select>
    </label>
  </div>

  {#if terpilih && meta}
    <Bagian
      id="nasional"
      judul="Harga nasional"
      keterangan="Rata-rata semua provinsi yang melapor. Pita menunjukkan rentang provinsi termurah sampai termahal."
    >
      <Ringkasan k={terpilih} jumlahProvinsi={meta.jumlah_provinsi} />
      <!-- Tombol rentang diletakkan di atas grafik, bukan di bar atas: ia hanya mengubah grafik, bukan harga terkini. -->
      <div class="rentang">
        <Segmen
          label="Rentang grafik"
          bind:nilai={tahun}
          pilihan={[{ nilai: 1, label: '1 tahun' }, { nilai: 3, label: '3 tahun' }, { nilai: 0, label: 'Sejak 2020' }]}
        />
      </div>
      <GrafikTren data={tren} satuan={terpilih.satuan} />
    </Bagian>

    <Bagian
      id="provinsi"
      judul="Per provinsi"
      keterangan="Laporan terakhir tiap provinsi dalam 14 hari terakhir. Letak kotak mengikuti peta secara kasar; arahkan kursor atau fokus ke kotak untuk detail."
    >
      <PetaProvinsi data={provinsi} {komoditas} />
    </Bagian>

    <Bagian
      id="komoditas"
      judul="Semua komoditas"
      keterangan="Perubahan harga nasional terhadap tanggal laporan terdekat 7 hari, 30 hari, dan setahun sebelumnya. Klik nama komoditas untuk melihat detailnya."
    >
      <PapanKomoditas {daftar} terpilih={komoditas} onpilih={pilih} />
    </Bagian>

    <Bagian
      id="lonjakan"
      judul="Lonjakan 30 hari terakhir"
      keterangan="Harga di satu provinsi yang 25% atau lebih di atas median 28 hari sebelumnya. Median dipakai supaya satu hari aneh tidak menggeser patokan."
    >
      <TabelLonjakan semua={lonjakan} {komoditas} />
    </Bagian>

    <Bagian
      id="idul-fitri"
      judul="Menjelang Idul Fitri"
      keterangan="Rata-rata harga 1–14 hari sebelum Idul Fitri dibanding 45–90 hari sebelumnya, per kategori, 2020–2026."
    >
      <GrafikIdulFitri data={idul} />
    </Bagian>
  {/if}

  <Bagian id="metodologi" judul="Metodologi dan batasan">
    <div class="prosa">
      <p>
        Sumber: <a href="https://www.bi.go.id/hargapangan">PIHPS Nasional, Bank Indonesia</a>, harga harian pasar tradisional.
        Data diambil maksimal sekali sehari, dirapikan dengan Python, lalu disusun menjadi gudang data DuckDB dengan dbt dan
        28 tes kualitas data. Halaman ini meminta data ke <a href="/docs">API FastAPI</a> yang menghitung semua angka dengan
        SQL di gudang data.
      </p>
      <ul>
        <li>Harga nasional adalah rata-rata provinsi yang melapor pada hari itu, bukan harga konsumen nasional resmi.</li>
        <li>
          Baris kategori di PIHPS tidak selalu sama dengan rata-rata subkomoditasnya (3,8% berselisih lebih dari 5%), jadi
          hanya subkomoditas yang dipakai.
        </li>
        <li>Beberapa provinsi sering tidak melapor. Peringkat termurah dan termahal untuk provinsi itu perlu dibaca hati-hati.</li>
        <li>PIHPS tidak melapor di akhir pekan dan hari libur; perubahan 7/30 hari memakai tanggal laporan terdekat sebelumnya.</li>
      </ul>
      <p class="kecil">
        Ikon: <a href="https://lucide.dev">Lucide</a> (ISC). Grafik: <a href="https://observablehq.com/plot/">Observable Plot</a>.
      </p>
    </div>
  </Bagian>
</main>

<Tip />

<style>
  .judul {
    padding: 48px 0 28px;
    max-width: 760px;
  }
  h1 {
    font-size: clamp(30px, 4.4vw, 46px);
    line-height: 1.08;
    letter-spacing: -0.025em;
    margin: 0 0 14px;
    font-weight: 650;
  }
  .lead {
    margin: 0;
    color: var(--tinta-2);
    font-size: 17px;
  }
  .galat {
    padding: 12px 14px;
    border: 1px solid var(--naik);
    border-radius: 6px;
  }
  /* Kontrol menempel di atas saat menggulir, supaya pilihan komoditas selalu terlihat. */
  .kontrol {
    position: sticky;
    top: 0;
    z-index: 5;
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 12px 20px;
    padding: 12px 0;
    background: var(--bidang);
    border-bottom: 1px solid var(--garis);
  }
  /* Di HP bar kontrol tidak menempel: tingginya hampir seperlima layar. */
  @media (max-width: 600px) {
    .kontrol {
      position: static;
    }
  }
  .rentang {
    margin: 28px 0 4px;
  }
  label {
    display: grid;
    gap: 4px;
    font-size: 12px;
    color: var(--redup);
  }
  select {
    min-width: min(320px, 100%);
    padding: 8px 34px 8px 10px;
    font-size: 15px;
    font-weight: 600;
    color: var(--tinta);
    border: 1px solid var(--garis);
    border-radius: 6px;
    background: var(--permukaan);
    appearance: none;
    background-image: linear-gradient(45deg, transparent 50%, var(--redup) 50%),
      linear-gradient(135deg, var(--redup) 50%, transparent 50%);
    background-position: calc(100% - 17px) 55%, calc(100% - 12px) 55%;
    background-size: 5px 5px;
    background-repeat: no-repeat;
  }
  .prosa {
    max-width: 680px;
    color: var(--tinta-2);
  }
  .prosa p:first-child {
    margin-top: 0;
  }
  .prosa li {
    margin-bottom: 6px;
  }
  .kecil {
    font-size: 13px;
    color: var(--redup);
  }
</style>
