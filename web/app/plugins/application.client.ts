/* L'application installée : de quoi l'installer, et une page qui s'affiche sans réseau. */
export default defineNuxtPlugin((nuxt) => {
  guetterInstallation()
  if (import.meta.dev || !('serviceWorker' in navigator)) return
  // Après la page : ce travail ne retarde rien.
  nuxt.hook('app:mounted', () => {
    setTimeout(() => navigator.serviceWorker.register('/sw.js').catch(() => {}), 3000)
  })
})
