import type { Ref } from 'vue'

/** Une pastille qui glisse sous l'onglet actif, d'une ligne à l'autre aussi. Renvoie son style, ou `undefined` tant qu'elle n'a pas de place. */
export function usePastille(barre: Readonly<Ref<HTMLElement | null>>, actif: string, quand: () => unknown) {
  const place = ref<{ x: number, y: number, l: number, h: number } | null>(null)
  const situer = () => {
    const ici = barre.value?.querySelector<HTMLElement>(actif)
    place.value = ici ? { x: ici.offsetLeft, y: ici.offsetTop, l: ici.offsetWidth, h: ici.offsetHeight } : null
  }
  let taille: ResizeObserver | undefined
  onMounted(() => {
    taille = new ResizeObserver(situer)
    taille.observe(barre.value!)
    void document.fonts.ready.then(situer)
  })
  onBeforeUnmount(() => taille?.disconnect())
  watch(quand, situer, { flush: 'post' })
  return computed(() => place.value ? { transform: `translate(${place.value.x}px, ${place.value.y}px)`, width: `${place.value.l}px`, height: `${place.value.h}px` } : undefined)
}
