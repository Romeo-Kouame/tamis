import type { Ref } from 'vue'

/** Une pastille qui glisse sous l'onglet actif. Renvoie son style, ou `undefined` tant qu'elle n'a pas de place. */
export function usePastille(barre: Readonly<Ref<HTMLElement | null>>, actif: string, quand: () => unknown) {
  const place = ref<{ x: number, l: number } | null>(null)
  const situer = () => {
    const ici = barre.value?.querySelector<HTMLElement>(actif)
    place.value = ici ? { x: ici.offsetLeft, l: ici.offsetWidth } : null
  }
  let taille: ResizeObserver | undefined
  onMounted(() => {
    taille = new ResizeObserver(situer)
    taille.observe(barre.value!)
    void document.fonts.ready.then(situer)
  })
  onBeforeUnmount(() => taille?.disconnect())
  watch(quand, situer, { flush: 'post' })
  return computed(() => place.value ? { transform: `translateX(${place.value.x}px)`, width: `${place.value.l}px` } : undefined)
}
