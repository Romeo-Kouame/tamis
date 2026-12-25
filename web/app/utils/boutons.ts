/* Les boutons suivent la souris et répondent au clic. Idées reprises d'Evil Buttons (evilbuttons.com, licence Apache 2.0),
   réécrites en CSS : voir « .btn » dans main.css. Deux écouteurs pour toute la page, aucun par bouton. */

function viser(bouton: HTMLElement, x: number, y: number) {
  bouton.style.setProperty('--x', `${x}px`)
  bouton.style.setProperty('--y', `${y}px`)
}
const trouver = (e: Event) => (e.target as Element | null)?.closest?.<HTMLElement>('.btn:not(:disabled)')

function onde(bouton: HTMLElement, x: number, y: number) {
  viser(bouton, x, y)
  if (calme()) return
  const { width, height } = bouton.getBoundingClientRect()
  // Assez grande pour atteindre le coin le plus éloigné.
  const rayon = Math.hypot(Math.max(x, width - x), Math.max(y, height - y)) * 1.4
  bouton.animate(
    [{ '--rayon': '0px', 'opacity': 1 }, { '--rayon': `${rayon}px`, 'opacity': 0 }] as Keyframe[],
    { duration: 600, easing: 'cubic-bezier(.22, 1, .36, 1)', pseudoElement: '::before' },
  )
}

export function animerBoutons() {
  const passif = { passive: true, capture: true }
  window.addEventListener('pointermove', (e) => {
    const bouton = e.pointerType === 'mouse' && trouver(e)
    if (!bouton) return
    const { left, top } = bouton.getBoundingClientRect()
    viser(bouton, e.clientX - left, e.clientY - top)
  }, passif)
  window.addEventListener('pointerdown', (e) => {
    const bouton = trouver(e)
    if (!bouton) return
    const { left, top } = bouton.getBoundingClientRect()
    onde(bouton, e.clientX - left, e.clientY - top)
  }, passif)
  // Au clavier, pas de souris : l'onde part du centre.
  window.addEventListener('click', (e) => {
    const bouton = e.detail === 0 && trouver(e)
    if (bouton) onde(bouton, bouton.offsetWidth / 2, bouton.offsetHeight / 2)
  }, passif)
}
