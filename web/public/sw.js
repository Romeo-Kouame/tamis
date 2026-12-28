/* Sans réseau, une page de Tamis le dit au lieu de l'erreur du navigateur. Rien d'autre n'est gardé :
   ni fichier, ni résultat, ni réponse du serveur. Une page ouverte vient donc toujours du site. */
const RESERVE = 'tamis-hors-ligne-1', PAGE = '/hors-ligne.html'
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(RESERVE).then(c => c.add(new Request(PAGE, { cache: 'reload' }))).then(() => self.skipWaiting()))
})
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then(noms => Promise.all(noms.filter(n => n !== RESERVE).map(n => caches.delete(n)))).then(() => self.clients.claim()))
})
self.addEventListener('fetch', (e) => {
  if (e.request.mode !== 'navigate') return
  e.respondWith(fetch(e.request).catch(async () => await caches.match(PAGE) ?? Response.error()))
})
