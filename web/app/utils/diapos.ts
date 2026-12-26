/* Le mode présentation : une idée par écran, et la place des grains sur chacun. Les grains gardent leur numéro : ils se déplacent d'un graphique au suivant. */
import { type Cube, EFFECTIF, type Mesure, regrouper, valeurDe } from './cube.ts'
import { hasard } from './grains.ts'
import { nombre, periode } from './nombres.ts'
import type { Trace } from './toile.ts'
import type { Decision, Resultat } from './types.ts'

export interface Colonne { nom: string, v: number, texte: string, vise: boolean }
export type Figure =
  | { sorte: 'pluie' | 'sol' }
  | { sorte: 'colonnes', legende: string, colonnes: Colonne[] }
  | { sorte: 'nuage', legende: string, points: [number, number][] }
export interface Cadre { x: number, y: number, l: number, h: number }

export const GRAINS = 400
const VIDE = { valeurs: {}, periode: null }

/** La moyenne par ligne : c'est elle que compare une décision, jamais le total. */
const parLigne = (m: Mesure, g: { somme: number, remplies: number, lignes: number }) => g.remplies ? g.somme / g.remplies : null
const ecrire = (m: Mesure, v: number) => m.role === 'rate' ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : nombre(v)

export function figureDe(cube: Cube, res: Resultat, d: Decision): Figure | null {
  const constat = res.findings.find(f => f.id === d.finding)
  const mesure = [EFFECTIF, ...cube.measures].find(m => m.id === d.filter.measure)
  if (d.finding.startsWith('correlation')) {
    const e = res.dashboard.sample, rang = (id?: string) => e?.measures.findIndex(m => m.id === id) ?? -1
    const x = rang(constat?.measure?.id), y = rang(constat?.other?.id)
    if (!e || x < 0 || y < 0) return null
    const points = e.v[x]!.flatMap((v, i): [number, number][] => v === null || e.v[y]![i] == null ? [] : [[v, e.v[y]![i]!]])
    return { sorte: 'nuage', points: points.slice(0, GRAINS), legende: `${e.measures[y]!.label} selon ${e.measures[x]!.label.toLowerCase()}. Un grain est une ligne${e.rows > points.length ? ' tirée au hasard' : ''}.${points.some(p => p[1] < 0) ? ' En orange, sous zéro.' : ''}` }
  }
  const dimension = cube.dimensions.find(x => x.id === d.filter.dimension)
  const unite = mesure?.unit && mesure.role !== 'rate' ? `, en ${mesure.unit.toUpperCase()}` : ''
  if (dimension && mesure && mesure !== EFFECTIF) {
    const colonnes = [...regrouper(cube, mesure.id, dimension.id, VIDE)].flatMap(([i, g]): Colonne[] => {
      const v = parLigne(mesure, g)
      return v === null || i === dimension.empty ? [] : [{ nom: dimension.values[i!]!.label, v, texte: ecrire(mesure, v), vise: dimension.values[i!]!.label === d.filter.value }]
    }).sort((a, b) => b.v - a.v)
    const quoi = mesure.role === 'rate' ? `Part «\u00a0${mesure.value ?? 'Oui'}\u00a0»` : `${mesure.label}, moyenne par ligne`
    return colonnes.length > 1 ? { sorte: 'colonnes', colonnes, legende: `${quoi}, selon ${dimension.label.toLowerCase()}${unite}` } : null
  }
  if (d.filter.dimension) {
    // La mesure n'est pas dans le tableau de bord : le constat porte ses deux moyennes.
    const chiffre = (id: string) => constat?.figures.find(f => f.id === id) as { value?: number, text: string } | undefined
    const ici = chiffre('mean'), autres = chiffre('rest')
    if (typeof ici?.value !== 'number' || typeof autres?.value !== 'number') return null
    return { sorte: 'colonnes', legende: 'Moyennes par ligne', colonnes: [
      { nom: d.filter.value ?? 'Ce groupe', v: ici.value, texte: ici.text, vise: true },
      { nom: 'Les autres', v: autres.value, texte: autres.text, vise: false },
    ] }
  }
  if (!mesure || cube.periods.length < 3) return null
  const g = regrouper(cube, mesure.id, 't', VIDE), [de, a] = (d.filter.period ?? []).map(p => cube.periods.indexOf(p))
  const precis = de !== undefined && de >= 0 && a !== undefined && a - de < cube.periods.length - 1
  const colonnes = cube.periods.map((p, i): Colonne => {
    const v = valeurDe(mesure.role, g.get(i)) ?? 0
    return { nom: periode(p, cube.period, true), v, texte: ecrire(mesure, v), vise: precis && i >= de && i <= a }
  })
  return { sorte: 'colonnes', colonnes, legende: `${mesure.role === 'rate' ? `Part «\u00a0${mesure.value ?? 'Oui'}\u00a0»` : mesure.label}, de ${periode(cube.periods[0]!, cube.period)} à ${periode(cube.periods.at(-1)!, cube.period)}${unite}` }
}

/** Sur un écran étroit, on garde la valeur visée et les plus grandes. */
export function reduire(colonnes: Colonne[], max: number): Colonne[] {
  if (colonnes.length <= max) return colonnes
  const vise = colonnes.find(c => c.vise)
  const gardees = new Set([...(vise ? [vise] : []), ...[...colonnes].sort((a, b) => Math.abs(b.v) - Math.abs(a.v))].slice(0, max))
  return colonnes.filter(c => gardees.has(c))
}

/** Hauteur de la ligne du zéro et taille d'un pas de valeur, dans un cadre. */
export function mettreAEchelle(colonnes: { v: number }[], h: number) {
  const haut = Math.max(0, ...colonnes.map(c => c.v)), bas = Math.min(0, ...colonnes.map(c => c.v))
  return { parUnite: h / (haut - bas || 1), zero: haut / (haut - bas || 1) * h }
}

/** Le plus petit grain qui remplit toutes les colonnes sans dépasser le nombre de grains. */
export function calibrer(colonnes: { v: number }[], l: number, h: number) {
  const { parUnite, zero } = mettreAEchelle(colonnes, h), pas = l / colonnes.length
  for (let d = 5; ; d += 0.5) {
    const parRang = Math.max(1, Math.floor(pas * 0.74 / d)), nombres = colonnes.map(c => c.v ? Math.max(1, Math.round(Math.abs(c.v) * parUnite / d * parRang)) : 0)
    // Au-delà de cette taille, une colonne ne tient plus dans sa largeur : le surplus est coupé.
    if (d > 60 || nombres.reduce((a, b) => a + b, 0) <= GRAINS) return { d, parRang, zero, pas, nombres, hauteurs: nombres.map(n => Math.ceil(n / parRang) * d) }
  }
}

const grain = (i: number, x: number, y: number, d: number, teinte: Trace['teinte'], opacite = 1): Trace =>
  ({ cle: `g${i}`, x: x - d / 2, y: y - d / 2, l: d, h: d, arrondi: d / 2, teinte, opacite, retard: i % 40 * 6 })

/** La place de tous les grains. Ceux qui ne servent pas s'effacent sur place. */
export function disposer(figure: Figure | null, zone: Cadre, ecran: { l: number, h: number }): Trace[] {
  const r = hasard(23), sortie: Trace[] = []
  if (figure?.sorte === 'nuage') {
    const xs = figure.points.map(p => p[0]), ys = figure.points.map(p => p[1])
    const x0 = Math.min(...xs), y0 = Math.min(...ys), lx = Math.max(...xs) - x0 || 1, ly = Math.max(...ys) - y0 || 1
    const d = Math.max(5, Math.min(12, zone.l / 60))
    figure.points.forEach(([x, y], i) => sortie.push(grain(i, zone.x + d + (x - x0) / lx * (zone.l - 2 * d), zone.y + zone.h - d - (y - y0) / ly * (zone.h - 2 * d), d, y < 0 ? 's2' : 's1', 0.85)))
  }
  else if (figure?.sorte === 'colonnes') {
    const { colonnes } = figure, { d, parRang, zero, pas, nombres } = calibrer(colonnes, zone.l, zone.h)
    colonnes.forEach((c, k) => {
      const n = nombres[k]!, sens = c.v < 0 ? 1 : -1
      for (let j = 0; j < n && sortie.length < GRAINS; j++) {
        const rang = Math.floor(j / parRang), x = zone.x + (k + 0.5) * pas + (j % parRang - (parRang - 1) / 2) * d
        sortie.push(grain(sortie.length, x, zone.y + zero + sens * (rang + 0.5) * d, d * 0.88, c.vise ? 'citron' : c.v < 0 ? 's2' : 's1'))
      }
    })
  }
  else if (figure?.sorte === 'sol') {
    // Tout est tamisé : les grains sont rangés en bas de l'écran.
    const rangs = 4, colonnes = GRAINS / rangs, pas = ecran.l / colonnes, d = Math.min(pas * 0.78, 14)
    for (let i = 0; i < GRAINS; i++) sortie.push(grain(i, (i % colonnes + 0.5) * pas, ecran.h - (Math.floor(i / colonnes) + 0.6) * Math.max(d * 1.3, 7), d, i % 37 === 5 ? 'citron' : 's1', 0.9))
  }
  else {
    for (let i = 0; i < GRAINS; i++) {
      const d = 4 + r() * 11
      sortie.push(grain(i, zone.x + r() * zone.l, zone.y + r() * zone.h, d, i % 23 === 7 ? 'citron' : 's1', 0.35 + r() * 0.6))
    }
  }
  for (let i = sortie.length; i < GRAINS; i++) sortie.push(grain(i, zone.x + r() * zone.l, zone.y + zone.h, 4, 's1', 0))
  return sortie
}
