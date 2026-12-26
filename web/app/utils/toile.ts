/* Dessine des formes sur une toile et les fait passer d'une disposition à l'autre.
   Une forme garde son nom (« cle ») : la case d'une carte de chaleur devient la même barre, le même point, la même surface.
   Hors de la page, sans calcul de style ni de mise en page : c'est ce qui garde l'animation fluide sur un petit téléphone. */
import { adoucir, animer } from './mouvement.ts'

export type Teinte = 's1' | 's2' | 'encre' | 'fond' | 'sur-citron' | 'citron'
export interface Trace {
  cle: string
  x: number, y: number, l: number, h: number
  arrondi: number
  teinte: Teinte
  /** Part de la teinte dans la surface : 1 pour la couleur pleine. */
  force?: number
  opacite?: number
  /** Départ décalé, en millisecondes. */
  retard?: number
}
type Rvb = [number, number, number]
const PAS = 9 // x, y, largeur, hauteur, arrondi, rouge, vert, bleu, opacité

export function creerToile(toile: HTMLCanvasElement) {
  const ctx = toile.getContext('2d')!
  const couleurs = new Map<string, Rvb>()
  let formes: Trace[] = []
  let partantes: string[] = []
  let vu = new Float64Array(0), but = vu, depart = vu
  let largeur = 0, hauteur = 0, echelle = 1, actif: number | null = null
  let arreter = () => {}
  /* Loin de l'écran, rien n'est dessiné : la toile se met à jour quand le lecteur s'en approche. */
  let proche = false
  const oeil = new IntersectionObserver((vus) => {
    proche = vus.at(-1)!.isIntersecting
    if (proche) dessiner()
  }, { rootMargin: '500px' })
  oeil.observe(toile)

  /* Les couleurs viennent de la charte, dans le thème affiché. */
  const couleur = (nom: string): Rvb => {
    let c = couleurs.get(nom)
    if (!c) {
      toile.style.color = `var(--${nom})`
      ctx.fillStyle = getComputedStyle(toile).color
      const hex = parseInt(String(ctx.fillStyle).slice(1), 16)
      couleurs.set(nom, c = [hex >> 16, hex >> 8 & 255, hex & 255])
    }
    return c
  }
  const viser = () => {
    const fond = couleur('surface')
    but = new Float64Array((formes.length + partantes.length) * PAS)
    formes.forEach((f, i) => {
      const t = couleur(f.teinte), k = f.force ?? 1
      but.set([f.x, f.y, f.l, f.h, f.arrondi, ...t.map((v, c) => fond[c]! + (v - fond[c]!) * k), f.opacite ?? 1], i * PAS)
    })
  }

  function dessiner() {
    if (!proche) return
    ctx.setTransform(echelle, 0, 0, echelle, 0, 0)
    ctx.clearRect(0, 0, largeur, hauteur)
    for (let j = 0; j < vu.length; j += PAS) {
      const a = vu[j + 8]!, l = vu[j + 2]!, h = vu[j + 3]!
      if (a < 0.01 || l <= 0 || h <= 0) continue
      ctx.globalAlpha = a
      ctx.fillStyle = `rgb(${vu[j + 5]!.toFixed()} ${vu[j + 6]!.toFixed()} ${vu[j + 7]!.toFixed()})`
      ctx.beginPath()
      ctx.roundRect(vu[j]!, vu[j + 1]!, l, h, Math.min(vu[j + 4]!, l / 2, h / 2))
      ctx.fill()
    }
    if (actif !== null && actif < formes.length) {
      const j = actif * PAS
      ctx.globalAlpha = 1
      ctx.strokeStyle = `rgb(${couleur('encre').join(' ')})`
      ctx.lineWidth = 2
      ctx.beginPath()
      ctx.roundRect(vu[j]! - 1, vu[j + 1]! - 1, vu[j + 2]! + 2, vu[j + 3]! + 2, Math.min(vu[j + 4]! + 1, vu[j + 2]! / 2 + 1, vu[j + 3]! / 2 + 1))
      ctx.stroke()
    }
  }

  return {
    /** Nouvelle disposition. Les formes connues se déplacent, les nouvelles grandissent, les autres s'effacent. */
    aller(suite: Trace[], duree: number) {
      arreter()
      const avant = new Map<string, number>()
      ;[...formes.map(f => f.cle), ...partantes].forEach((c, i) => avant.set(c, i * PAS))
      const ancien = vu
      const reste = new Set(suite.map(f => f.cle))
      formes = suite
      partantes = duree ? [...avant.keys()].filter(c => !reste.has(c) && ancien[avant.get(c)! + 8]! > 0.01) : []
      viser()
      depart = but.slice()
      formes.forEach((f, i) => {
        const a = avant.get(f.cle), j = i * PAS
        if (a !== undefined) depart.set(ancien.subarray(a, a + PAS), j)
        else depart.set([f.x + f.l / 2, f.y + f.h / 2, 0, 0], j)
      })
      partantes.forEach((c, i) => {
        const a = avant.get(c)!, j = (formes.length + i) * PAS
        depart.set(ancien.subarray(a, a + PAS), j)
        but.set(ancien.subarray(a, a + PAS - 1), j) // elle reste en place et s'efface
      })
      vu = depart.slice()
      const total = duree && duree + Math.max(0, ...formes.map(f => f.retard ?? 0))
      const arrivee = but, origine = depart
      arreter = animer(total, (t) => {
        if (t >= total) {
          vu = arrivee.slice(0, formes.length * PAS)
          partantes = []
        }
        else {
          for (let i = 0; i * PAS < vu.length; i++) {
            const e = adoucir(Math.min(1, Math.max(0, (t - (formes[i]?.retard ?? 0)) / duree)))
            for (let j = i * PAS; j < (i + 1) * PAS; j++) vu[j] = origine[j]! + (arrivee[j]! - origine[j]!) * e
          }
        }
        dessiner()
      })
    },
    dimensionner(l: number, h: number) {
      const e = Math.min(2, devicePixelRatio || 1)
      if (l === largeur && h === hauteur && e === echelle) return
      largeur = l
      hauteur = h
      echelle = e
      toile.width = Math.round(l * e)
      toile.height = Math.round(h * e)
      dessiner()
    },
    /** Le thème a changé : mêmes places, nouvelles couleurs. */
    recolorer() {
      arreter()
      couleurs.clear()
      partantes = []
      viser()
      vu = but.slice()
      dessiner()
    },
    survoler(i: number | null) {
      if (i === actif) return
      actif = i
      dessiner()
    },
    /** La forme sous le pointeur, ou la plus proche à moins de « marge » pixels. */
    trouver(x: number, y: number, marge = 0): number | null {
      let mieux = marge, trouve: number | null = null
      for (let i = formes.length - 1; i >= 0; i--) {
        const f = formes[i]!
        if ((f.opacite ?? 1) < 0.3) continue
        const d = Math.hypot(Math.max(f.x - x, 0, x - f.x - f.l), Math.max(f.y - y, 0, y - f.y - f.h))
        if (d === 0 && !marge) return i
        if (d <= mieux) [mieux, trouve] = [d - 1e-9, i]
      }
      return trouve
    },
    detruire() {
      arreter()
      oeil.disconnect()
    },
  }
}
