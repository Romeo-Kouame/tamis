/* Une erreur chez un visiteur ne se voit pas d'ici : le site la signale, une fois, sans dire chez qui. */
const MAX = 5

export default defineNuxtPlugin((nuxt) => {
  if (import.meta.dev) return
  const vues = new Set<string>(), router = useRouter()
  function signaler(e: unknown, place = '') {
    const message = utile(e)
    if (!message || vues.has(message) || vues.size >= MAX) return
    vues.add(message)
    const body = {
      message, place: /^[\w-]{1,60}$/.test(place) ? place : '',
      page: modeleDePage(router.currentRoute.value.matched.at(-1)?.path), browser: navigateur(navigator.userAgent),
    }
    // Un signalement perdu ne doit pas créer une nouvelle erreur.
    void $fetch('/api/v1/browser-errors', { method: 'POST', body, retry: 0, keepalive: true }).catch(() => {})
  }
  nuxt.hook('vue:error', (e, composant) => signaler(e, composant?.$options.__name))
  addEventListener('error', e => signaler(e.error))
  addEventListener('unhandledrejection', e => signaler(e.reason))
})
