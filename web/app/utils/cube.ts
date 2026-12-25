/* Le cube du moteur, filtré dans le navigateur. Chaque case porte des sommes et des effectifs. */
export type Role = 'sum' | 'mean' | 'rate'
export interface Mesure { id: string, label: string, role: Role, unit: string | null, value: string | null }
export interface Dimension { id: string, label: string, values: { label: string }[], empty: number, others: number }
export interface Cube {
  period: string | null
  time_label: string | null
  periods: string[]
  dimensions: Dimension[]
  measures: Mesure[]
  cells: { t: (number | null)[], d: number[][], n: number[], m: { sum: number[], count: number[] }[] }
}
export interface Choix { valeurs: Record<string, number[]>, periode: [number, number] | null }
export interface Groupe { lignes: number, somme: number, remplies: number }

export const EFFECTIF: Mesure = { id: 'rows', label: 'Nombre de lignes', role: 'sum', unit: null, value: null }

/** Regroupe les cases gardées par la sélection : par période (« t »), par catégorie, ou tout ensemble. */
export function regrouper(cube: Cube, mesure: string, par: string | null, sel: Choix): Map<number | null, Groupe> {
  const { t, d, n, m } = cube.cells
  const place = (id: string) => cube.dimensions.findIndex(x => x.id === id)
  const valeurs = m[cube.measures.findIndex(x => x.id === mesure)]
  const cles = par === 't' ? t : par ? d[place(par)]! : null
  const filtres = Object.entries(sel.valeurs).filter(([, v]) => v.length).map(([id, v]) => [d[place(id)]!, new Set(v)] as const)
  const groupes = new Map<number | null, Groupe>()
  for (let i = 0; i < n.length; i++) {
    const quand = t[i]!
    if (sel.periode && (quand === null || quand < sel.periode[0] || quand > sel.periode[1])) continue
    if (filtres.some(([col, garde]) => !garde.has(col[i]!))) continue
    const cle = cles ? cles[i]! : null
    let g = groupes.get(cle)
    if (!g) groupes.set(cle, g = { lignes: 0, somme: 0, remplies: 0 })
    g.lignes += n[i]!
    g.somme += valeurs ? valeurs.sum[i]! : n[i]!
    g.remplies += valeurs ? valeurs.count[i]! : n[i]!
  }
  return groupes
}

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
  const lignes = new Map<number, Map<number, number>>()
  for (const i of [...regrouper(cube, mesure.id, a, sans).keys()] as number[]) {
    const g = regrouper(cube, mesure.id, b, { ...sans, valeurs: { ...sans.valeurs, [a]: [i] } })
    const valeurs = [...g].flatMap(([j, x]): [number, number][] => {
      const v = valeurDe(mesure.role, x)
      return j === null || v === null ? [] : [[j, v]]
    })
    if (valeurs.length) lignes.set(i, new Map(valeurs))
  }
  return lignes
}

/** Graduations rondes qui couvrent les valeurs. */
export function graduer(bas: number, haut: number, pas = 4): number[] {
  if (!(haut > bas)) haut = bas + 1
  const brut = (haut - bas) / pas, dix = 10 ** Math.floor(Math.log10(brut))
  const saut = [1, 2, 2.5, 5, 10].map(k => k * dix).find(s => s >= brut)!
  const debut = Math.floor(bas / saut), fin = Math.ceil(haut / saut)
  return Array.from({ length: fin - debut + 1 }, (_, i) => +((debut + i) * saut).toPrecision(12))
}
