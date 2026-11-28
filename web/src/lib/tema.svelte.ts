// Tema terang/gelap. Pilihan pengguna (tombol) menang atas pengaturan sistem, dan disimpan di localStorage.
// Grafik membaca warna dari variabel CSS, jadi grafik digambar ulang setiap kali tema berubah.

type Pilihan = 'light' | 'dark' | null

function bacaPilihan(): Pilihan {
  try {
    const t = localStorage.getItem('tema')
    return t === 'light' || t === 'dark' ? t : null
  } catch {
    return null
  }
}

const media = window.matchMedia('(prefers-color-scheme: dark)')

export const tema = $state({ pilihan: bacaPilihan(), sistemGelap: media.matches })

media.addEventListener('change', (e) => (tema.sistemGelap = e.matches))

export const gelap = () => (tema.pilihan ? tema.pilihan === 'dark' : tema.sistemGelap)

export function gantiTema() {
  const baru = gelap() ? 'light' : 'dark'
  document.documentElement.dataset.theme = baru
  tema.pilihan = baru
  try {
    localStorage.setItem('tema', baru)
  } catch {
    /* mode privat: pilihan hanya berlaku sampai halaman ditutup */
  }
}

export const warna = (nama: string) => getComputedStyle(document.documentElement).getPropertyValue(nama).trim()
