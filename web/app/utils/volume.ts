const directe = () => !!document.createElement('canvas').getContext('webgl2')

let reponse: Promise<boolean> | undefined
/** Vrai si le navigateur sait dessiner en volume. La réponse est gardée pour toute la visite. */
export const volumePossible = () => reponse ??= new Promise((repondre) => {
  if (economie()) return repondre(false)
  // Les navigateurs plus anciens ne savent pas poser la question hors de la page.
  if (!('OffscreenCanvas' in window)) return repondre(directe())
  const sonde = new Worker(new URL('../scene/sonde.ts', import.meta.url), { type: 'module' })
  const finir = (r: boolean) => {
    sonde.terminate()
    repondre(r)
  }
  sonde.onmessage = e => finir(e.data === true || directe())
  sonde.onerror = () => finir(directe())
})

/** Rend la main au navigateur entre deux étapes d'un long travail : un toucher ou un défilement passe d'abord. */
export const souffler = () => {
  const s = (globalThis as { scheduler?: { yield?: () => Promise<void> } }).scheduler
  return s?.yield ? s.yield() : new Promise<void>(suite => setTimeout(suite))
}
