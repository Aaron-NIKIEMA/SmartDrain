// Service worker de l'espace agent. Complété à la compilation (vite.config.js).
// Il garde l'application elle-même ; les données et la file d'actions sont
// gérées par la page (src/file.js), l'API n'est donc jamais mise en cache ici.
const CACHE = 'smartdrain-__VERSION__'
const FICHIERS = ['/agent', '/icone.svg', '/icone-192.png', '/agent.webmanifest', ...__FICHIERS__]

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE)
    .then((c) => c.addAll(FICHIERS.map((f) => new Request(f, { cache: 'reload' }))))
    .then(() => self.skipWaiting()))
})

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((noms) => Promise.all(noms.filter((n) => n.startsWith('smartdrain-') && n !== CACHE).map((n) => caches.delete(n))))
    .then(() => self.clients.claim()))
})

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return
  const cle = e.request.mode === 'navigate' ? '/agent' : e.request
  e.respondWith(caches.open(CACHE).then((c) => c.match(cle)).then((r) => r || fetch(e.request)))
})
