/* Un seul moteur pour tout ce qui se transforme : des nombres glissent, toujours depuis l'état affiché. */
export const calme = () => document.hidden || document.documentElement.dataset.economie === '1' || matchMedia('(prefers-reduced-motion: reduce)').matches
export const adoucir = (k: number) => 1 - (1 - k) ** 4

/** Appelle « image » avec l'avancement réel (0 à 1) jusqu'à la fin. Renvoie de quoi arrêter. */
export function animer(duree: number, image: (temps: number) => void): () => void {
  if (!duree || calme()) {
    image(duree)
    return () => {}
  }
  const depart = performance.now()
  let raf = requestAnimationFrame(function suite(t) {
    const passe = Math.min(duree, Math.max(0, t - depart))
    image(passe)
    if (passe < duree) raf = requestAnimationFrame(suite)
  })
  return () => cancelAnimationFrame(raf)
}
