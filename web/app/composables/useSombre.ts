/** Vrai si le thème affiché est sombre, qu'il vienne de l'appareil ou du bouton. */
export function useSombre() {
  const sombre = ref(false)
  let guet: MutationObserver | undefined, systeme: MediaQueryList | undefined
  const lire = () => {
    const choix = document.documentElement.dataset.theme
    sombre.value = choix ? choix === 'dark' : !!systeme?.matches
  }
  onMounted(() => {
    systeme = matchMedia('(prefers-color-scheme: dark)')
    systeme.addEventListener('change', lire)
    guet = new MutationObserver(lire)
    guet.observe(document.documentElement, { attributeFilter: ['data-theme'] })
    lire()
  })
  onBeforeUnmount(() => {
    systeme?.removeEventListener('change', lire)
    guet?.disconnect()
  })
  return sombre
}
