import { svelte } from '@sveltejs/vite-plugin-svelte'
import { defineConfig } from 'vite'

// Hasil build ditaruh di ../public: Vercel menyajikannya dari CDN, dan FastAPI menyajikannya saat lokal.
// Saat `npm run dev`, permintaan /api diteruskan ke FastAPI (uvicorn app:app di port 8000).
export default defineConfig({
  plugins: [svelte()],
  build: { outDir: '../public', emptyOutDir: true },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
