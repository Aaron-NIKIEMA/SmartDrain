import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

/** Écrit sw.js avec la liste exacte des fichiers compilés, pour l'usage hors ligne. */
const serviceWorker = () => ({
  name: 'smartdrain-sw',
  apply: 'build',
  enforce: 'post',
  generateBundle(_, bundle) {
    const fichiers = Object.keys(bundle).filter((f) => /\.(js|css|woff2)$/.test(f)).map((f) => `/${f}`).sort()
    const html = readFileSync('index.html', 'utf8')
    const source = readFileSync('src/sw.js', 'utf8')
    const version = createHash('sha256').update(fichiers.join() + html + source).digest('hex').slice(0, 12)
    this.emitFile({
      type: 'asset', fileName: 'sw.js',
      source: source.replace('__VERSION__', version).replace('__FICHIERS__', JSON.stringify(fichiers)),
    })
  },
})

export default defineConfig({
  plugins: [react(), serviceWorker()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
