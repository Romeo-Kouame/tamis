/* Ce qu'un nuage de lignes montre, dit en une phrase simple. Les calculs portent sur les lignes dessinées. */
import { lier, nombre } from './nombres.ts'

export interface Grandeur { label: string, unit: string | null }
export interface Amas { i: number, nom: string, n: number, milieu: number, negatifs: number }

/** La valeur sous laquelle se trouve la part « q » des valeurs. */
export function quantile(tries: number[], q: number): number {
  const p = (tries.length - 1) * q, bas = Math.floor(p)
  return tries[bas]! + ((tries[bas + 1] ?? tries[bas]!) - tries[bas]!) * (p - bas)
}
const ranger = (v: number[]) => [...v].sort((a, b) => a - b)
const dire = (v: number, u: string | null) => nombre(Math.abs(v) >= 100 ? Math.round(v) : v, u)
const pourcent = (v: number) => `${nombre(Math.round(v * 100))}\u00a0%`

export function grouper(valeurs: (number | null)[], cles: number[], garde: boolean[], nom: (i: number) => string): Amas[] {
  const tas = new Map<number, number[]>()
  valeurs.forEach((v, k) => {
    if (v !== null && garde[k]) tas.set(cles[k]!, [...tas.get(cles[k]!) ?? [], v])
  })
  return [...tas].map(([i, v]) => ({ i, nom: nom(i), n: v.length, milieu: quantile(ranger(v), 0.5), negatifs: v.filter(x => x < 0).length })).sort((a, b) => a.i - b.i)
}

/** Le commentaire d'un groupe, au survol de son nom. */
export const direGroupe = (g: Amas, m: Grandeur) => lier([
  `« ${g.nom} » : ${nombre(g.n)} ${g.n > 1 ? 'lignes dessinées' : 'ligne dessinée'}.`,
  g.n > 1 ? `La moitié sont au-dessus de ${dire(g.milieu, m.unit)}, l'autre moitié en dessous.` : '',
  g.negatifs ? `${g.negatifs === g.n ? 'Toutes sont négatives' : `${pourcent(g.negatifs / g.n)} sont négatives`}.` : '',
].filter(Boolean).join(' '))

export function lireGroupes(groupes: Amas[], m: Grandeur): string {
  // Un groupe de quelques lignes ne dit rien de sûr.
  const surs = groupes.filter(g => g.n >= 5).sort((a, b) => a.milieu - b.milieu), bas = surs[0], haut = surs.at(-1)
  if (!bas || !haut || surs.length < 2) return 'Trop peu de lignes pour comparer les groupes.'
  if (bas.milieu === haut.milieu) return lier(`Tous les groupes ont le même milieu pour « ${m.label} » : ${dire(bas.milieu, m.unit)}.`)
  const perte = bas.negatifs / bas.n
  return lier(`Le groupe le plus haut est « ${haut.nom} » (milieu à ${dire(haut.milieu, m.unit)}), le plus bas est « ${bas.nom} » (milieu à ${dire(bas.milieu, m.unit)})${perte > 0.5 ? `, dont ${perte === 1 ? 'toutes les lignes' : `${pourcent(perte)} des lignes`} sont sous zéro` : ''}.`)
}

export function lireRepartition(valeurs: number[], m: Grandeur): string {
  if (valeurs.length < 5) return 'Trop peu de lignes pour décrire une répartition.'
  const v = ranger(valeurs), negatifs = v.filter(x => x < 0).length
  return lier(`La moitié des lignes ont « ${m.label} » entre ${dire(quantile(v, 0.25), m.unit)} et ${dire(quantile(v, 0.75), m.unit)}. Le milieu est à ${dire(quantile(v, 0.5), m.unit)}${negatifs ? `, et ${pourcent(negatifs / v.length)} des lignes sont sous zéro` : ''}.`)
}

/** Une force de lien en mots. Les seuils sont ceux que l'on enseigne d'habitude. */
export const force = (r: number) => Math.abs(r) >= 0.7 ? 'fort' : Math.abs(r) >= 0.4 ? 'moyen' : Math.abs(r) >= 0.2 ? 'faible' : 'très faible'
export function lireLien(r: number, x: Grandeur, y: Grandeur): string {
  return lier(`Quand « ${x.label} » augmente, « ${y.label} » a tendance à ${r > 0 ? 'augmenter' : 'baisser'}. Le lien est ${force(r)}${Math.abs(r) < 0.4 ? Math.abs(r) < 0.2 ? ' : à lui seul, il n\'aide presque pas à prévoir' : ' : il y a beaucoup d\'exceptions' : ''}.`)
}

/** Où se place une ligne parmi les autres. */
export function situer(v: number, valeurs: number[], m: Grandeur): string {
  const dessous = valeurs.filter(x => x < v).length / valeurs.length, dessus = valeurs.filter(x => x > v).length / valeurs.length
  if (dessous >= 0.9) return `« ${m.label} » : parmi les plus élevées`
  if (dessus >= 0.9) return `« ${m.label} » : parmi les plus basses`
  return dessous >= dessus ? `« ${m.label} » : plus que ${pourcent(dessous)} des lignes` : `« ${m.label} » : moins que ${pourcent(dessus)} des lignes`
}
