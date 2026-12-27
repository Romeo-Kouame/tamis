/* L'ancre de chaque partie d'un résultat : une adresse à partager, et l'endroit où la page s'arrête. */
export const ANCRES = { decisions: 'decisions', tableau: 'tableau-de-bord', comprendre: 'comprendre', simulation: 'et-si', qualite: 'qualite', exports: 'exports' } as const
export type Partie = keyof typeof ANCRES
export const partieDe = (ancre: string) => (Object.keys(ANCRES) as Partie[]).find(p => `#${ANCRES[p]}` === ancre)
