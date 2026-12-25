/* Où va chaque grain : au croisement de deux mesures, dans une tranche, ou sous sa catégorie. */
export interface Echelle { bas: number, haut: number }
export const part = (v: number, e: Echelle) => (v - e.bas) / ((e.haut - e.bas) || 1)

/** Empile les grains tranche par tranche, de bas en haut. Renvoie x et y du centre, y depuis le bas. */
export function empilerGrains(valeurs: (number | null)[], e: Echelle, l: number, h: number, d: number) {
  const tranches = Math.max(1, Math.floor(l / (d + 1))), pile = new Map<number, number>()
  const rang = valeurs.map((v) => {
    if (v === null) return null
    const t = Math.min(tranches - 1, Math.floor(part(v, e) * tranches)), n = pile.get(t) ?? 0
    pile.set(t, n + 1)
    return [t, n] as const
  })
  // Une pile trop haute se tasse : aucun grain ne sort du cadre.
  const pas = Math.min(d + 1, (h - d) / Math.max(1, ...pile.values()))
  return rang.map(r => r && { x: (r[0] + 0.5) * l / tranches, y: d / 2 + r[1] * pas })
}

/** Un essaim par catégorie : à hauteur de sa valeur, écarté de ses voisins. */
export function essaimer(valeurs: (number | null)[], groupes: number[], ordre: number[], e: Echelle, l: number, h: number, d: number) {
  const large = l / Math.max(1, ordre.length), compte = new Map<string, number>(), vus = new Map<string, number>()
  const cle = (i: number) => `${groupes[i]}|${Math.round(part(valeurs[i]!, e) * h / d)}`
  valeurs.forEach((v, i) => v !== null && compte.set(cle(i), (compte.get(cle(i)) ?? 0) + 1))
  return valeurs.map((v, i) => {
    const g = ordre.indexOf(groupes[i]!)
    if (v === null || g < 0) return null
    const c = cle(i), n = compte.get(c)!, k = vus.get(c) ?? 0
    vus.set(c, k + 1)
    const pas = Math.min(d + 1, (large - d - 6) / Math.max(1, n - 1))
    return { x: (g + 0.5) * large + (k - (n - 1) / 2) * pas, y: part(v, e) * h }
  })
}
