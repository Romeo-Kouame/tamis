import type { RouterScrollBehavior } from 'vue-router'

/* Un filtre ou un onglet change l'adresse sans changer de page : la lecture reste où elle est.
   Sans cela, chaque clic ramènerait à l'ancre inscrite dans l'adresse.
   Nuxt pose sa propre règle au même moment (app:created) : celle-ci passe juste après et la prolonge. */
export default defineNuxtPlugin((nuxt) => {
  const { options } = useRouter()
  nuxt.hook('app:created', () => {
    const suite = options.scrollBehavior
    const rester: RouterScrollBehavior = (to, from, place) =>
      to.path === from.path && ('vue' in to.query || (to.hash === from.hash && to.fullPath !== from.fullPath))
        ? place ?? false
        : suite?.(to, from, place)
    options.scrollBehavior = rester
  })
})
