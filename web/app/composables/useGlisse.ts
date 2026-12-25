/** Suit une liste de nombres en douceur, toujours depuis l'état affiché : un nouveau clic interrompt et repart de là. */
export function useGlisse(cible: () => number[], duree = 480) {
  const vu = shallowRef(cible())
  let arreter = () => {}
  watch(cible, (fin) => {
    arreter()
    const debut = vu.value
    if (debut.length !== fin.length) {
      vu.value = fin
      return
    }
    arreter = animer(duree, (t) => {
      const e = adoucir(t / duree)
      vu.value = t === duree ? fin : fin.map((v, i) => debut[i]! + (v - debut[i]!) * e)
    })
  })
  onBeforeUnmount(() => arreter())
  return vu
}
