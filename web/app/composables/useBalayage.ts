/** Au doigt, un geste franc vers la gauche ou la droite passe à la partie voisine. Un tableau ou un graphique qui défile garde son geste. */
export function useBalayage(cible: () => HTMLElement | null | undefined, aller: (sens: 1 | -1) => void) {
  let depart: { x: number, y: number, t: number } | null = null
  /* Ce qui se tire déjà de côté : un tableau large, un curseur, un graphique que l'on parcourt du doigt. */
  function pris(e: Event) {
    for (let n = e.target as Element | null; n && n !== cible(); n = n.parentElement) {
      if (n.matches('input, select, textarea, canvas, svg, dialog, [role="slider"], [tabindex="0"], [data-geste]')) return true
      if (n.scrollWidth > n.clientWidth + 4 && /auto|scroll/.test(getComputedStyle(n).overflowX)) return true
    }
    return false
  }
  const poser = (e: TouchEvent) => {
    const d = e.touches[0]!
    // Le bord de l'écran appartient au geste « retour » du téléphone.
    depart = e.touches.length > 1 || d.clientX < 28 || d.clientX > innerWidth - 28 || pris(e) ? null : { x: d.clientX, y: d.clientY, t: e.timeStamp }
  }
  const lever = (e: TouchEvent) => {
    const d = e.changedTouches[0]
    if (!depart || !d) return
    const x = d.clientX - depart.x, y = d.clientY - depart.y, vite = e.timeStamp - depart.t < 700
    depart = null
    if (vite && Math.abs(x) > 60 && Math.abs(x) > 2 * Math.abs(y) && !getSelection()?.toString()) aller(x < 0 ? 1 : -1)
  }
  const lacher = () => depart = null
  watch(cible, (n, avant) => {
    avant?.removeEventListener('touchstart', poser)
    avant?.removeEventListener('touchend', lever)
    avant?.removeEventListener('touchcancel', lacher)
    n?.addEventListener('touchstart', poser, { passive: true })
    n?.addEventListener('touchend', lever, { passive: true })
    n?.addEventListener('touchcancel', lacher, { passive: true })
  }, { flush: 'post' })
}
