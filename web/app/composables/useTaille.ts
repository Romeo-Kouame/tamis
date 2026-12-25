/** Largeur et hauteur d'un élément, tenues à jour. Zéro tant qu'il n'est pas affiché. */
export function useTaille(cible: () => HTMLElement | null | undefined) {
  const taille = shallowRef({ l: 0, h: 0 })
  let observe: ResizeObserver | undefined
  onMounted(() => {
    observe = new ResizeObserver(([e]) => {
      const { width: l, height: h } = e!.contentRect
      if (l !== taille.value.l || h !== taille.value.h) taille.value = { l, h }
    })
    watch(cible, (el, _, nettoyer) => {
      if (!el) return
      observe!.observe(el)
      nettoyer(() => observe!.unobserve(el))
    }, { immediate: true, flush: 'post' })
  })
  onBeforeUnmount(() => observe?.disconnect())
  return taille
}
