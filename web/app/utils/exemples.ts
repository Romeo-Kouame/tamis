import type { Cube } from './cube'

/** Des questions que le serveur comprend sans IA, faites avec les colonnes du fichier. */
export function exemplesQuestions(cube: Cube): string[] {
  const nombres = cube.measures.filter(m => m.role !== 'rate'), m = nombres[0], d = cube.dimensions
  if (!m) return ['Combien de lignes ?']
  const premiere = d[0]?.label, autre = d[1]?.label, seconde = nombres[1] ?? m
  return [
    premiere && `${premiere} : le plus faible « ${m.label} » ?`,
    autre && `${autre} : le plus fort « ${seconde.label} » ?`,
    cube.periods.length > 1 && `Comment évolue « ${m.label} » ?`,
    !d.length && `« ${m.label} » au total ?`,
  ].filter(x => !!x) as string[]
}
