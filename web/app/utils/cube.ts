/* Le cube du moteur, filtré dans le navigateur. Chaque case porte des sommes et des effectifs. */
export type Role = 'sum' | 'mean' | 'rate'
export interface Mesure { id: string, label: string, role: Role, unit: string | null, value: string | null }
export interface Dimension { id: string, label: string, values: { label: string }[], empty: number, others: number }
/* --- Pour l'onglet « Comprendre ». Absents des analyses d'avant le 27 décembre 2026. --- */
export interface PartMesure { id: string, total: number, count: number, needed: number, reached: number, negative: number, top: [string, number][] }
/** « wide » : trop de valeurs pour les graphiques, mais une liste à trier. */
export interface Part { id: string, label: string, count: number, wide: boolean, measures: PartMesure[] }
/** Un total par jour du calendrier. « m » suit l'ordre des mesures du cube. */
export interface Jours { label: string, start: string, cut: boolean, n: number[], m: { sum: number[], count: number[] }[] }
export interface Rupture {
  measure: Mesure, dimension: { id: string, label: string } | null, value: string | null
  series: (number | null)[], at: number, before: number, after: number, percent: number | null
}
export interface Ruptures { unit: string, starts: string[], tests: number, main: { measure: Mesure, series: (number | null)[] }, found: Rupture[] }
/** La suite probable d'une mesure, ou pourquoi elle ne se prévoit pas. */
export interface MesurePrevue extends Mesure {
  series: (number | null)[], reason?: 'short' | 'flat' | 'erratic' | 'gaps'
  method?: 'level' | 'trend' | 'season', tests?: number, /** Valeur probable, bas, haut. */ points?: [number, number, number][]
}
/** « started » : la première période prévue a déjà commencé dans le fichier. */
export interface Previsions { unit: string, starts: string[], ahead: string[], started: boolean, needed: number, periods: number, measures: MesurePrevue[] }
export interface ColonneLigne { id: string, name: string, unit: string | null, type: string }
export interface Cube {
  period: string | null
  time_label: string | null
  periods: string[]
  dimensions: Dimension[]
  measures: Mesure[]
  cells: { t: (number | null)[], d: number[][], n: number[], m: { sum: number[], count: number[] }[] }
  shares?: Part[], days?: Jours | null, breaks?: Ruptures | null, forecast?: Previsions | null
  /** Jour de la semaine (0 : lundi), heure, lignes, puis somme et effectif de chaque mesure. */
  hours?: number[][] | null
  /** Absent d'un résultat partagé : ses lignes ne se montrent pas. */
  rows?: { columns: ColonneLigne[], hidden: string[] }
}
export interface Choix { valeurs: Record<string, number[]>, periode: [number, number] | null }
export interface Groupe { lignes: number, somme: number, remplies: number }

export const EFFECTIF: Mesure = { id: 'rows', label: 'Nombre de lignes', role: 'sum', unit: null, value: null }

/** Les cases gardées par la sélection. */
function filtrer(cube: Cube, sel: Choix): (i: number) => boolean {
  const { t, d } = cube.cells
  const filtres = Object.entries(sel.valeurs).filter(([, v]) => v.length)
    .map(([id, v]) => [d[cube.dimensions.findIndex(x => x.id === id)]!, new Set(v)] as const)
  return (i) => {
    const quand = t[i]!
    if (sel.periode && (quand === null || quand < sel.periode[0] || quand > sel.periode[1])) return false
    return filtres.every(([col, garde]) => garde.has(col[i]!))
  }
}

/** Regroupe les cases gardées par la sélection : par période (« t »), par catégorie, ou tout ensemble. */
export function regrouper(cube: Cube, mesure: string, par: string | null, sel: Choix): Map<number | null, Groupe> {
  const { n, m } = cube.cells
  const valeurs = m[cube.measures.findIndex(x => x.id === mesure)]
  const cles = par ? colonneDe(cube, par) : null, garde = filtrer(cube, sel)
  const groupes = new Map<number | null, Groupe>()
  for (let i = 0; i < n.length; i++) {
    if (!garde(i)) continue
    const cle = cles ? cles[i]! : null
    let g = groupes.get(cle)
    if (!g) groupes.set(cle, g = { lignes: 0, somme: 0, remplies: 0 })
    g.lignes += n[i]!
    g.somme += valeurs ? valeurs.sum[i]! : n[i]!
    g.remplies += valeurs ? valeurs.count[i]! : n[i]!
  }
  return groupes
}

const colonneDe = (cube: Cube, id: string): (number | null)[] => id === 't' ? cube.cells.t : cube.cells.d[cube.dimensions.findIndex(x => x.id === id)]!

/** Total pour ce qui s'additionne, moyenne ou part sinon. */
export const valeurDe = (role: Role, g: Groupe | undefined): number | null =>
  !g ? null : role === 'sum' ? g.somme : g.remplies ? g.somme / g.remplies : null

/** La période de même durée, juste avant. Null si le fichier ne remonte pas assez loin. */
export function periodeAvant(p: [number, number] | null): [number, number] | null {
  if (!p) return null
  const duree = p[1] - p[0] + 1
  return p[0] >= duree ? [p[0] - duree, p[0] - 1] : null
}

/** Une valeur par ligne (« a ») et par colonne (« b » : une catégorie ou « t »). Les filtres posés sur ces deux axes sont ignorés. */
export function croiser(cube: Cube, mesure: Mesure, a: string, b: string, sel: Choix): Map<number, Map<number, number>> {
  const sans = { valeurs: { ...sel.valeurs, [a]: [], ...(b === 't' ? {} : { [b]: [] }) }, periode: b === 't' ? null : sel.periode }
  const { n, m } = cube.cells, valeurs = m[cube.measures.findIndex(x => x.id === mesure.id)]
  const ca = colonneDe(cube, a), cb = colonneDe(cube, b), garde = filtrer(cube, sans)
  const groupes = new Map<number, Map<number, Groupe>>()
  // Une seule lecture du cube, quel que soit le nombre de lignes et de colonnes.
  for (let i = 0; i < n.length; i++) {
    const ligne = ca[i]!, colonne = cb[i]!
    if (ligne === null || colonne === null || !garde(i)) continue
    let l = groupes.get(ligne)
    if (!l) groupes.set(ligne, l = new Map())
    let g = l.get(colonne)
    if (!g) l.set(colonne, g = { lignes: 0, somme: 0, remplies: 0 })
    g.lignes += n[i]!
    g.somme += valeurs ? valeurs.sum[i]! : n[i]!
    g.remplies += valeurs ? valeurs.count[i]! : n[i]!
  }
  return new Map([...groupes].flatMap(([i, l]): [number, Map<number, number>][] => {
    const pleines = [...l].flatMap(([j, g]): [number, number][] => {
      const v = valeurDe(mesure.role, g)
      return v === null ? [] : [[j, v]]
    })
    return pleines.length ? [[i, new Map(pleines)]] : []
  }))
}

/** Graduations rondes qui couvrent les valeurs. */
export function graduer(bas: number, haut: number, pas = 4): number[] {
  if (!(haut > bas)) haut = bas + 1
  const brut = (haut - bas) / pas, dix = 10 ** Math.floor(Math.log10(brut))
  const saut = [1, 2, 2.5, 5, 10].map(k => k * dix).find(s => s >= brut)!
  const debut = Math.floor(bas / saut), fin = Math.ceil(haut / saut)
  return Array.from({ length: fin - debut + 1 }, (_, i) => +((debut + i) * saut).toPrecision(12))
}
/** Les formes d'une comparaison : les mêmes valeurs, comparées, suivies dans le temps, ou placées selon deux mesures. */
export type FormeBarres = 'barres' | 'courbes' | 'nuage'
