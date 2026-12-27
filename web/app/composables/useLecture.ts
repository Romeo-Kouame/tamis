/* Lire un graphique marque par marque : la souris la désigne, les flèches passent à la suivante, Entrée ouvre ses lignes. */
export function useLecture(nombre: () => number, colonnes: () => number, ouvrir: (i: number) => void) {
  const actif = ref<number | null>(null)
  function touche(e: KeyboardEvent) {
    const pas = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: colonnes(), ArrowUp: -colonnes() }[e.key]
    if (pas) {
      const suite = actif.value === null ? 0 : actif.value + pas
      if (suite >= 0 && suite < nombre()) actif.value = suite
    }
    else if ((e.key === 'Enter' || e.key === ' ') && actif.value !== null) ouvrir(actif.value)
    else if (e.key === 'Escape' && actif.value !== null) actif.value = null
    else return
    e.preventDefault()
  }
  watch(nombre, () => actif.value = null)
  return { actif, touche }
}
