/* La toile du tamis, vue de près : elle se creuse là où quelque chose pèse. Immobile, elle ne dessine rien. */
import { calme } from './mouvement.ts'

const MAILLE = 34

export function creerEtoffe(toile: HTMLCanvasElement) {
  const ctx = toile.getContext('2d')!
  let l = 0, h = 0, raf = 0
  /* Le creux : place, et profondeur. */
  let vu = { x: 0, y: 0, p: 0 }, but = { x: 0, y: 0, p: 0 }, repos = but

  function dessiner() {
    ctx.clearRect(0, 0, l, h)
    ctx.strokeStyle = '#aab1ff'
    const portee = Math.max(220, Math.min(l, h) * 0.62)
    const point = (x: number, y: number): [number, number] => {
      const dx = vu.x - x, dy = vu.y - y, k = Math.exp(-(dx * dx + dy * dy) / (2 * portee * portee)) * vu.p
      return [x + dx * k, y + dy * k]
    }
    // Deux familles de fils croisés, en biais. Un fil sur quatre est plus marqué, comme une vraie trame.
    // Ils dépassent du cadre : le creux les tire vers lui sans découvrir de bord.
    const marge = MAILLE * 12, long = l + h + marge, pas = 26
    for (const sens of [1, -1]) {
      for (const fort of [false, true]) {
        ctx.lineWidth = fort ? 1.4 : 0.8
        ctx.globalAlpha = fort ? 0.34 : 0.17
        ctx.beginPath()
        for (let i = 0, d = -h - marge; d < long; d += MAILLE, i++) {
          if ((i % 4 === 0) !== fort) continue
          for (let y = -marge, premier = true; y <= h + marge; y += pas) {
            const x = sens > 0 ? d + y : d + h - y
            if (x < -marge || x > l + marge) continue
            const [px, py] = point(x, y)
            if (premier) ctx.moveTo(px, py)
            else ctx.lineTo(px, py)
            premier = false
          }
        }
        ctx.stroke()
      }
    }
  }
  function image() {
    const k = 0.085
    vu = { x: vu.x + (but.x - vu.x) * k, y: vu.y + (but.y - vu.y) * k, p: vu.p + (but.p - vu.p) * k }
    const fini = Math.abs(but.x - vu.x) + Math.abs(but.y - vu.y) < 0.6 && Math.abs(but.p - vu.p) < 0.004
    if (fini) vu = { ...but }
    dessiner()
    raf = fini ? 0 : requestAnimationFrame(image)
  }
  const aller = () => {
    if (calme()) {
      vu = { ...but }
      dessiner()
    }
    else raf ||= requestAnimationFrame(image)
  }

  return {
    dimensionner(largeur: number, hauteur: number) {
      const e = Math.min(2, devicePixelRatio || 1), neuf = !l
      l = largeur
      h = hauteur
      toile.width = Math.round(l * e)
      toile.height = Math.round(h * e)
      ctx.setTransform(e, 0, 0, e, 0, 0)
      repos = { x: l > 900 ? l * 0.7 : l * 0.5, y: h * 0.62, p: 0.42 }
      but = repos
      // À l'arrivée, la toile est tendue ; elle se creuse sous les premiers grains.
      vu = neuf ? { ...repos, p: 0 } : { ...repos }
      dessiner()
      if (neuf) aller()
    },
    /** Quelque chose pèse ici. Un fichier pèse plus qu'un pointeur. */
    creuser(x: number, y: number, p = 0.5) {
      but = { x, y, p }
      aller()
    },
    relacher() {
      but = repos
      aller()
    },
    detruire: () => cancelAnimationFrame(raf),
  }
}
