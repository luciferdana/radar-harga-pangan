// Tooltip bersama untuk grafik buatan sendiri (peta provinsi). Isinya data terstruktur, bukan HTML,
// supaya nama provinsi dan angka selalu ditampilkan sebagai teks.

export interface IsiTip {
  judul: string
  baris: [string, string][]
  catatan?: string
}

export const tip = $state({ isi: null as IsiTip | null, x: 0, y: 0 })

export function tampilkan(isi: IsiTip, x: number, y: number) {
  tip.isi = isi
  tip.x = x
  tip.y = y
}

export function sembunyikan() {
  tip.isi = null
}
