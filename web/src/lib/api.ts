// Klien API bertipe. Bentuk data mengikuti model Pydantic di src/radar/api/app.py.

export interface Meta {
  tanggal_awal: string
  tanggal_akhir: string
  jumlah_provinsi: number
  jumlah_komoditas: number
  jumlah_baris: number
}

export interface Komoditas {
  komoditas: string
  kategori: string
  satuan: string
  tanggal: string
  harga: number
  n_lapor: number
  harga_termurah: number
  provinsi_termurah: string
  harga_termahal: number
  provinsi_termahal: string
  rasio: number
  ubah_7: number | null
  ubah_30: number | null
  ubah_365: number | null
  spark: number[]
}

export interface TitikTren {
  minggu: string
  rata2: number
  termurah: number
  termahal: number
}

export interface HargaProvinsi {
  provinsi: string
  wilayah: string
  tanggal: string
  harga: number
  ubah_30: number | null
}

export interface Lonjakan {
  tanggal: string
  provinsi: string
  wilayah: string
  komoditas: string
  harga: number
  median_28h: number
  naik_pct: number
}

export interface IdulFitri {
  tahun: number
  kategori: string
  naik_pct: number
}

async function ambil<T>(path: string): Promise<T> {
  const r = await fetch(path)
  if (!r.ok) throw new Error(`Gagal memuat ${path} (${r.status})`)
  return r.json() as Promise<T>
}

const k = encodeURIComponent

export const api = {
  meta: () => ambil<Meta>('/api/meta'),
  komoditas: () => ambil<Komoditas[]>('/api/komoditas'),
  tren: (nama: string, tahun: number) => ambil<TitikTren[]>(`/api/komoditas/${k(nama)}/tren?tahun=${tahun}`),
  provinsi: (nama: string) => ambil<HargaProvinsi[]>(`/api/komoditas/${k(nama)}/provinsi`),
  lonjakan: (hari = 30) => ambil<Lonjakan[]>(`/api/lonjakan?hari=${hari}`),
  idulFitri: () => ambil<IdulFitri[]>('/api/idul-fitri'),
}
