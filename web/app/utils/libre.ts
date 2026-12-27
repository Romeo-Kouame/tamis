/* « Mon graphique » : une mesure, un axe, un découpage et une forme, choisis par le lecteur et gardés dans l'adresse. */
import { type Choix, type Cube, EFFECTIF, type Mesure, regrouper, valeurDe } from './cube.ts'
import { titreMesure, titreValeur } from './comprendre.ts'
import { lier, periodesCourtes } from './nombres.ts'

export type FormeLibre = 'barres' | 'courbe' | 'parts'
export interface Reglages { mesure: string, axe: string, serie: string, forme: FormeLibre }
export interface SerieLibre { nom: string, is: number[], valeurs: (number | null)[], /** Son rang dans la palette ; −1 : le gris des autres. */ teinte: number }
export interface TraceLibre { mesure: Mesure, axe: { id: string, nom: string }, serie: { id: string, nom: string } | null, forme: FormeLibre, noms: string[], places: number[][], series: SerieLibre[], titre: string }
export const MAX_SERIES = 6

const nomAxe = (cube: Cube, id: string) => id === 't' ? cube.time_label ?? 'Période' : cube.dimensions.find(d => d.id === id)!.label

export function axesDe(cube: Cube) {
  return [...(cube.periods.length > 1 ? [{ id: 't', nom: nomAxe(cube, 't') }] : []), ...cube.dimensions.map(d => ({ id: d.id, nom: d.label }))]
}

/** Lit « m6~d1~d2~barres ». Ce qui n'existe pas dans ce fichier reprend une valeur qui existe. */
export function lireReglages(cube: Cube, texte: string | undefined): Reglages {
  const [m, a, s, f] = (texte ?? '').split('~'), axes = axesDe(cube).map(x => x.id)
  const mesure = m === EFFECTIF.id || cube.measures.some(x => x.id === m) ? m! : (cube.measures.find(x => x.role === 'sum') ?? cube.measures[0] ?? EFFECTIF).id
  const axe = axes.includes(a!) ? a! : axes[0] ?? ''
  const serie = s !== axe && s !== 't' && axes.includes(s!) ? s! : ''
  const r = { mesure, axe, serie, forme: (['barres', 'courbe', 'parts'] as const).find(x => x === f) ?? (axe === 't' ? 'courbe' : 'barres') }
  return { ...r, forme: formesDe(cube, r).includes(r.forme) ? r.forme : 'barres' }
}
export const ecrireReglages = (r: Reglages) => [r.mesure, r.axe, r.serie, r.forme].join('~')

/** Les formes qui disent vrai : une courbe suit le temps, un camembert partage un total. */
export function formesDe(cube: Cube, r: Pick<Reglages, 'mesure' | 'axe' | 'serie'>): FormeLibre[] {
  const m = cube.measures.find(x => x.id === r.mesure) ?? EFFECTIF
  return ['barres', ...(r.axe === 't' ? ['courbe' as const] : []), ...(r.axe !== 't' && !r.serie && m.role === 'sum' ? ['parts' as const] : [])]
}

const PAR_PERIODE: Record<string, string> = { day: 'jour', week: 'semaine', month: 'mois', year: 'année' }

export function tracer(cube: Cube, r: Reglages, sel: Choix): TraceLibre {
  const mesure = cube.measures.find(x => x.id === r.mesure) ?? EFFECTIF, somme = mesure.role === 'sum'
  const axe = { id: r.axe, nom: nomAxe(cube, r.axe) }, serie = r.serie ? { id: r.serie, nom: nomAxe(cube, r.serie) } : null
  const temps = r.axe === 't', dx = cube.dimensions.find(d => d.id === r.axe), ds = cube.dimensions.find(d => d.id === r.serie)
  const ensemble = regrouper(cube, mesure.id, r.axe, sel)
  const lire = (g: typeof ensemble, i: number) => valeurDe(mesure.role, g.get(i)) ?? (somme && temps ? 0 : null)
  const poids = (i: number) => valeurDe(mesure.role, ensemble.get(i)) ?? -Infinity
  const rangs = temps
    ? cube.periods.map((_, i) => i).filter(i => !sel.periode || (i >= sel.periode[0] && i <= sel.periode[1]))
    : [...ensemble.keys()].filter(i => i !== null).sort((a, b) => poids(b) - poids(a))
  const quoi = titreMesure(mesure)
  const titre = lier(`${quoi} par ${temps ? PAR_PERIODE[cube.period ?? ''] ?? 'période' : axe.nom.toLowerCase()}${serie ? ` et par ${serie.nom.toLowerCase()}` : ''}`)
  const base = { mesure, axe, serie, forme: r.forme, titre }
  const courtes = periodesCourtes(cube.periods, cube.period), noms = rangs.map(i => temps ? courtes[i]! : titreValeur(dx!, i))
  if (ds) {
    // Les plus fréquentes de tout le fichier : un filtre ne change donc ni les séries, ni leurs couleurs.
    const frequentes = [...regrouper(cube, EFFECTIF.id, ds.id, { valeurs: {}, periode: null })].sort((a, b) => b[1].lignes - a[1].lignes).map(([i]) => i!)
    const gardees = (frequentes.length > MAX_SERIES ? frequentes.slice(0, MAX_SERIES - 1) : frequentes).sort((a, b) => a - b), autres = frequentes.filter(i => !gardees.includes(i))
    const demandees = sel.valeurs[ds.id]?.length ? sel.valeurs[ds.id]! : null
    const groupes = [...gardees.map((i, teinte) => ({ is: [i], nom: titreValeur(ds, i), teinte })), ...(autres.length ? [{ is: autres, nom: `${autres.length} autres`, teinte: -1 }] : [])]
    const series = groupes.flatMap((g): SerieLibre[] => {
      const is = demandees ? g.is.filter(i => demandees.includes(i)) : g.is
      if (!is.length) return []
      const lu = regrouper(cube, mesure.id, r.axe, { ...sel, valeurs: { ...sel.valeurs, [ds.id]: is } })
      return lu.size ? [{ ...g, is, valeurs: rangs.map(i => lire(lu, i)) }] : []
    })
    return { ...base, noms, places: rangs.map(i => [i]), series }
  }
  const valeurs = rangs.map(i => lire(ensemble, i))
  if (r.forme !== 'parts') return { ...base, noms, places: rangs.map(i => [i]), series: [{ nom: quoi, is: [], teinte: 0, valeurs }] }
  // Une part négative ne se dessine pas ; au-delà de six, les petites se rejoignent.
  const parts = rangs.flatMap((i, k) => (valeurs[k] ?? 0) > 0 ? [{ i, nom: noms[k]!, v: valeurs[k]! }] : [])
  const tete = parts.length > MAX_SERIES ? parts.slice(0, MAX_SERIES - 1) : parts, reste = parts.slice(tete.length)
  return {
    ...base, noms: [...tete.map(x => x.nom), ...(reste.length ? [`${reste.length} autres`] : [])],
    places: [...tete.map(x => [x.i]), ...(reste.length ? [reste.map(x => x.i)] : [])],
    series: [{ nom: quoi, is: [], teinte: 0, valeurs: [...tete.map(x => x.v), ...(reste.length ? [reste.reduce((s, x) => s + x.v, 0)] : [])] }],
  }
}

/** Empiler n'a de sens que pour des parts d'un même total, toutes positives. */
export const empilable = (t: TraceLibre) => t.mesure.role === 'sum' && t.series.every(s => s.valeurs.every(v => (v ?? 0) >= 0))

/** La sélection qui redonne une barre, un point ou une part. */
export function choixMarque(t: TraceLibre, k: number, s: number, sel: Choix): Choix {
  const place = t.places[k]!, serie = t.series[s]!, valeurs = { ...sel.valeurs }
  if (t.serie) valeurs[t.serie.id] = serie.is
  if (t.axe.id === 't') return { valeurs, periode: [place[0]!, place[0]!] }
  return { valeurs: { ...valeurs, [t.axe.id]: place }, periode: sel.periode }
}
