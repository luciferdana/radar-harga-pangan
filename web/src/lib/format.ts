// Format angka dan tanggal ala Indonesia: Rp45.250, +1,8%, 12 Nov 2026.

export const BULAN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']

const angkaFmt = new Intl.NumberFormat('id-ID')

export const angka = (n: number) => angkaFmt.format(n)

export const rp = (n: number | null | undefined) => (n == null ? '–' : 'Rp' + angkaFmt.format(Math.round(n)))

export const ringkasRp = (n: number) => (n >= 1000 ? angkaFmt.format(Math.round(n / 1000)) + 'rb' : angkaFmt.format(n))

export function persen(x: number | null | undefined): string {
  if (x == null) return '–'
  const tanda = x > 0 ? '+' : x < 0 ? '−' : ''
  return tanda + Math.abs(x).toLocaleString('id-ID', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%'
}

export function tanggal(s: string): string {
  const d = new Date(s + 'T00:00:00Z')
  return `${d.getUTCDate()} ${BULAN[d.getUTCMonth()]} ${d.getUTCFullYear()}`
}

export type Arah = 'naik' | 'turun' | 'datar'

export const arah = (x: number | null | undefined): Arah =>
  x == null || Math.abs(x) < 0.05 ? 'datar' : x > 0 ? 'naik' : 'turun'
