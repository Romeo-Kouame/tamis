/** Suit une liste de nombres en douceur, toujours depuis l'état affiché : un nouveau clic interrompt et repart de là. */
export function useGlisse(cible: () => number[], duree = 480) {
  const vu = shallowRef(cible())
  let raf = 0
  const arreter = () => cancelAnimationFrame(raf)
  watch(cible, (fin) => {
    arreter()
    const debut = vu.value
    if (debut.length !== fin.length || document.hidden || matchMedia('(prefers-reduced-motion: reduce)').matches) {
      vu.value = fin
      return
    }
    const depart = performance.now()
    const image = (t: number) => {
      const k = Math.min(1, Math.max(0, (t - depart) / duree)), e = 1 - (1 - k) ** 4
      vu.value = k === 1 ? fin : fin.map((v, i) => debut[i]! + (v - debut[i]!) * e)
      if (k < 1) raf = requestAnimationFrame(image)
    }
    raf = requestAnimationFrame(image)
  })
  onBeforeUnmount(arreter)
  return vu
}
