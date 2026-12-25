/* La preuve d'une comparaison, valeur par valeur et période par période. */
import { type Cube, type Dimension, type Mesure, regrouper, valeurDe } from './cube.ts'
import type { Decision } from './types.ts'

const MAX_LIGNES = 8
const MAX_PERIODES = 24
export interface Serie { i: number, nom: string, valeurs: (number | null)[], total: number, vise: boolean }
export interface Preuve { mesure: Mesure, dimension: Dimension, series: Serie[], cachees: number }

/** Null si la décision ne se raconte pas ainsi : pas de date, trop de périodes, ou pas de catégorie. */
export function preuveDe(cube: Cube, decision: Decision): Preuve | null {
  const { filter } = decision
  const mesure = cube.measures.find(m => m.id === filter.measure), dimension = cube.dimensions.find(d => d.id === filter.dimension)
  const cible = dimension?.values.findIndex(v => v.label === filter.value) ?? -1
  if (!mesure || !dimension || cible < 0 || cube.periods.length < 3 || cube.periods.length > MAX_PERIODES) return null
  const ensemble = regrouper(cube, mesure.id, dimension.id, { valeurs: {}, periode: null })
  const series = dimension.values.flatMap((v, i): Serie[] => {
    const total = valeurDe(mesure.role, ensemble.get(i))
    if (total === null) return []
    const g = regrouper(cube, mesure.id, 't', { valeurs: { [dimension.id]: [i] }, periode: null })
    // Une période sans ligne vaut zéro pour un total, mais n'a pas de moyenne.
    const valeurs = cube.periods.map((_, t) => valeurDe(mesure.role, g.get(t)) ?? (mesure.role === 'sum' ? 0 : null))
    return [{ i, nom: v.label, valeurs, total, vise: i === cible }]
  }).sort((a, b) => b.total - a.total)
  // Trop de valeurs : les plus fréquentes restent, avec celle que vise la décision.
  const gardees = series.length <= MAX_LIGNES ? series : series.filter(s => s.vise || s.i < MAX_LIGNES - (cible < MAX_LIGNES ? 0 : 1))
  return { mesure, dimension, series: gardees, cachees: series.length - gardees.length }
}
