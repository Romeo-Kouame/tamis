/* Les lignes d'une analyse traversent la maille, puis se rangent en colonnes. Un grain est toujours une vraie ligne. */
import type { Cube } from './cube.ts'
import { hasard } from './grains.ts'
import { adoucir, animer } from './mouvement.ts'
import { periode } from './nombres.ts'

/** Au-delà, un échantillon régulier : la page dit alors combien de lignes elle montre. */
export const MAX_GRAINS = 1400
const MAX_COLONNES = 48

export interface Rang { id: string, nom: string, colonnes: { nom: string, court: string, lignes: number }[], place: Uint16Array }
export interface Lignes { total: number, montrees: number, rangs: Rang[] }

/** Les façons de ranger les lignes : par catégorie, puis dans le temps. */
export function lignesDe(cube: Cube, max = MAX_GRAINS): Lignes {
  const { t, d, n } = cube.cells
  const total = n.reduce((a, b) => a + b, 0), montrees = Math.min(max, total), pas = total / montrees
  const cases: number[] = []
  for (let i = 0, fin = 0; i < n.length; i++) {
    fin += n[i]!
    while (cases.length < montrees && (cases.length + 0.5) * pas < fin) cases.push(i)
  }
  const ranger = (id: string, nom: string, noms: [string, string][], cles: (number | null)[]): Rang => {
    const lignes = noms.map(() => 0)
    // Une valeur absente, ou une date illisible, va dans une dernière colonne : aucune ligne ne disparaît.
    const ou = (i: number) => Math.min(cles[i] ?? noms.length, noms.length)
    n.forEach((k, i) => lignes[ou(i)] = (lignes[ou(i)] ?? 0) + k)
    const garde = lignes.flatMap((k, i) => k ? [i] : [])
    return {
      id, nom, place: Uint16Array.from(cases, i => garde.indexOf(ou(i))),
      colonnes: garde.map(i => ({ nom: noms[i]?.[0] ?? 'vide', court: noms[i]?.[1] ?? 'vide', lignes: lignes[i]! })),
    }
  }
  const rangs = cube.dimensions.map((x, i) => ranger(x.id, x.label, x.values.map(v => [v.label, v.label]), d[i]!))
  const unites: Record<string, string> = { year: 'Année', month: 'Mois', week: 'Semaine' }
  if (cube.periods.length) rangs.push(ranger('t', unites[cube.period ?? ''] ?? 'Date', cube.periods.map(p => [periode(p, cube.period), periode(p, cube.period, true)]), t))
  const utiles = rangs.filter(r => r.colonnes.length > 1 && r.colonnes.length <= MAX_COLONNES)
  return { total, montrees, rangs: utiles.length ? utiles : [ranger('tout', 'Tout', [['Toutes les lignes', 'Toutes']], n.map(() => 0))] }
}

export interface Zone { x: number, y: number, l: number, h: number }

/** Empile les grains de chaque colonne, les plus gros possible dans la zone. Les lignes visées restent en bas. */
export function empiler(rang: Rang, vise: Uint8Array, zone: Zone) {
  const nb = rang.colonnes.length, largeur = zone.l / nb, utile = Math.max(largeur * 0.8, largeur - 14)
  const compte = Array.from<number>({ length: nb }).fill(0)
  for (const c of rang.place) compte[c]!++
  const plus = Math.max(...compte)
  let cote = 15, ligne = 1
  for (; cote > 1; cote -= 0.25) {
    ligne = Math.max(1, Math.floor(utile / cote))
    if (Math.ceil(plus / ligne) * cote <= zone.h) break
  }
  const but = new Float32Array(rang.place.length * 2), pose = compte.map(() => 0)
  for (const passe of [1, 0]) {
    rang.place.forEach((c, i) => {
      if (vise[i] !== passe) return
      const k = pose[c]!++
      but[i * 2] = zone.x + (c + 0.5) * largeur + (k % ligne - (ligne - 1) / 2) * cote
      but[i * 2 + 1] = zone.y + zone.h - (Math.floor(k / ligne) + 0.5) * cote
    })
  }
  return { but, rayon: cote * 0.43 }
}

const CHUTE = 400, TRAVERSEE = 640

export function creerVersement(toile: HTMLCanvasElement) {
  const ctx = toile.getContext('2d')!
  let l = 0, h = 0, n = 0, rayon = 4, actif: number | null = null, montre = false, chute = false
  let place: Uint16Array = new Uint16Array(0), vise: Uint8Array = new Uint8Array(0)
  let vu = new Float32Array(0), depart = vu, but = vu // x, y, rayon
  let restes: [x: number, y: number][] = [], reposes = 1
  let teintes = { propre: '#b4bbff', vise: '#d8f24a', retire: '#ff8a4c' }
  let arreter = () => {}

  /* Un seul tracé par couleur : mille grains coûtent quelques appels. */
  function dessiner() {
    ctx.clearRect(0, 0, l, h)
    for (const clair of [false, true]) {
      ctx.globalAlpha = clair ? 1 : 0.28
      for (const v of [0, 1]) {
        ctx.fillStyle = v ? teintes.vise : teintes.propre
        ctx.beginPath()
        for (let i = 0; i < n; i++) {
          const r = vu[i * 3 + 2]!
          if (r <= 0 || vise[i] !== v || (actif === null || place[i] === actif) !== clair) continue
          const x = vu[i * 3]!, y = vu[i * 3 + 1]!
          ctx.moveTo(x + r, y)
          ctx.arc(x, y, r, 0, 7)
        }
        ctx.fill()
      }
    }
    ctx.globalAlpha = 1
    ctx.fillStyle = teintes.retire
    restes.forEach(([x, y], i) => {
      const k = Math.min(1, Math.max(0, reposes * (1 + restes.length * 0.06) - i * 0.06))
      if (k) ctx.fillRect(x - 4.5, -12 + (y + 12) * k * k - 4.5, 9, 9)
    })
  }
  const viser = (b: { but: Float32Array, rayon: number }) => {
    rayon = b.rayon
    but = new Float32Array(n * 3)
    for (let i = 0; i < n; i++) but.set([b.but[i * 2]!, b.but[i * 2 + 1]!, rayon], i * 3)
  }

  return {
    dimensionner(largeur: number, hauteur: number) {
      const e = Math.min(2, devicePixelRatio || 1)
      l = largeur
      h = hauteur
      toile.width = Math.round(l * e)
      toile.height = Math.round(h * e)
      ctx.setTransform(e, 0, 0, e, 0, 0)
    },
    /** De nouvelles lignes : rien n'est encore tombé. */
    charger(vises: Uint8Array, couleurs: Partial<typeof teintes>) {
      arreter()
      vise = vises
      n = vises.length
      vu = new Float32Array(n * 3)
      teintes = { ...teintes, ...couleurs }
      montre = false
    },
    /** La place a changé. Pendant la chute, les lignes visent leur nouvelle colonne ; sinon tout se pose sans mouvement. */
    poser(rang: Rang, b: ReturnType<typeof empiler>, retires: [number, number][]) {
      place = rang.place
      restes = retires
      viser(b)
      if (chute) return
      arreter()
      reposes = 1
      vu = but.slice()
      montre = true
      dessiner()
    },
    /** Les lignes tombent, traversent la maille et se rangent, le bas des colonnes d'abord. */
    verser(rang: Rang, b: ReturnType<typeof empiler>, retires: [number, number][], maille: number) {
      arreter()
      place = rang.place
      restes = retires
      viser(b)
      montre = true
      const r = hasard(23), haut = Math.max(1, h - maille)
      const tirage = Array.from({ length: n }, (_, i) => ({ x: r() * l, retard: (h - but[i * 3 + 1]!) / haut * 1150 + r() * 260, pause: r() * 120 }))
      const total = 1150 + 260 + 120 + CHUTE + TRAVERSEE
      chute = true
      arreter = animer(total, (t) => {
        chute = t < total
        reposes = Math.min(1, t / 1100)
        for (let i = 0; i < n; i++) {
          const { x, retard, pause } = tirage[i]!, j = i * 3, bx = but[j]!, by = but[j + 1]!
          const a = (t - retard) / CHUTE, k = Math.min(1, Math.max(0, (t - retard - CHUTE - pause) / TRAVERSEE))
          vu[j] = x + (bx - x) * (1 - (1 - Math.min(1, k * 1.15)) ** 2)
          vu[j + 1] = k ? maille + (by - maille) * k * k : -12 + (maille + 12) * Math.min(1, Math.max(0, a)) ** 2
          vu[j + 2] = a <= 0 ? 0 : t >= total ? rayon : rayon * (0.7 + 0.3 * k)
        }
        dessiner()
      })
    },
    /** Chaque grain quitte sa colonne et rejoint la nouvelle, depuis l'endroit où il se trouve. */
    ranger(rang: Rang, b: ReturnType<typeof empiler>) {
      arreter()
      chute = false
      place = rang.place
      actif = null
      reposes = 1
      depart = vu.slice()
      viser(b)
      const origine = depart, arrivee = but, duree = 820
      arreter = animer(duree + 420, (t) => {
        for (let i = 0; i < n; i++) {
          const j = i * 3, k = Math.min(1, Math.max(0, (t - arrivee[j]! / l * 420) / duree)), e = adoucir(k)
          vu[j] = origine[j]! + (arrivee[j]! - origine[j]!) * e
          vu[j + 1] = origine[j + 1]! + (arrivee[j + 1]! - origine[j + 1]!) * e - Math.sin(Math.PI * e) * 34
          vu[j + 2] = origine[j + 2]! + (arrivee[j + 2]! - origine[j + 2]!) * e
        }
        dessiner()
      })
    },
    survoler(c: number | null) {
      if (c === actif || !montre) return
      actif = c
      dessiner()
    },
    detruire: () => arreter(),
  }
}
