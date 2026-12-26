/* « Et si ? » : les totaux du fichier, recalculés avec un autre prix, un autre coût ou d'autres quantités.
   Ce n'est pas une prévision : la réaction des clients est une hypothèse de l'utilisateur, jamais une valeur inventée ici. */
import { type Cube, type Mesure, regrouper } from './cube.ts'

/** Changements en pourcentage : 21 veut dire + 21 %. */
export interface Reglage { prix: number, cout: number, quantite: number }
export type Levier = keyof Reglage
/** Les colonnes du calcul, par leur identifiant dans le cube. Les ventes et la marge donnent le coût ; les ventes et le coût donnent la marge. */
export interface Roles { ventes: string | null, marge: string | null, cout: string | null }
export interface Scenario { dimension: string, roles: Roles, reglages: Record<number, Reglage> }
export interface Base { i: number, nom: string, lignes: number, valeur: number, ventes: number | null, cout: number | null, incompletes: number }

export const NEUTRE: Reglage = { prix: 0, cout: 0, quantite: 0 }
export const BORNES: Record<Levier, [number, number]> = { prix: [-50, 100], cout: [-50, 50], quantite: [-100, 100] }
export const neutre = (r: Reglage | undefined) => !r || (!r.prix && !r.cout && !r.quantite)

const simple = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
const MARGE = /marge|benefice|profit|margin/
const COUT = /cout|cost|depense|achat/
const VENTES = /montant|chiffre d.?affaires?|\bca\b|vente|recette|revenu|total|sales|revenue|amount/
const PAS_VENTES = /quantite|\bqte\b|nombre|taxe|\btva\b|remise|livraison/

/** Seul ce qui s'additionne peut être simulé. */
export const additives = (cube: Cube): Mesure[] => cube.measures.filter(m => m.role === 'sum')
const total = (cube: Cube, id: string) => regrouper(cube, id, null, { valeurs: {}, periode: null }).get(null)?.somme ?? 0

/** Devine les colonnes d'après leur nom. En cas de doute, il en laisse une vide plutôt que d'inventer un lien. */
export function devinerRoles(cube: Cube): Roles {
  const noms = additives(cube).map(m => ({ ...m, simple: simple(m.label) }))
  const marge = noms.find(m => MARGE.test(m.simple)) ?? null
  const cout = noms.find(m => m !== marge && COUT.test(m.simple)) ?? null
  const reference = marge ?? cout
  const ventes = noms.find(m => m !== marge && m !== cout && VENTES.test(m.simple) && !PAS_VENTES.test(m.simple) && (!reference || m.unit === reference.unit)) ?? null
  const roles = { ventes: ventes?.id ?? null, marge: marge?.id ?? null, cout: marge ? null : cout?.id ?? null }
  // Une marge plus grande que les ventes : ce ne sont pas les ventes.
  if (roles.ventes && roles.marge && total(cube, roles.marge) > total(cube, roles.ventes)) roles.ventes = null
  if (!roles.ventes && !roles.marge && !roles.cout) roles.ventes = noms[0]?.id ?? null
  return roles
}

/** Le nom de ce qu'on regarde bouger. */
export function resultatDe(cube: Cube, roles: Roles): { nom: string, unite: string | null } | null {
  const trouver = (id: string | null) => cube.measures.find(m => m.id === id)
  const m = trouver(roles.marge)
  if (m) return { nom: m.label, unite: m.unit }
  const v = trouver(roles.ventes), c = trouver(roles.cout)
  if (v && c) return { nom: 'Marge', unite: v.unit }
  return v || c ? { nom: (v ?? c)!.label, unite: (v ?? c)!.unit } : null
}

/** Un prix n'agit que sur des ventes, et un coût ne se déduit que si l'on connaît aussi la marge. */
export const leviersDe = (roles: Roles): Levier[] => [
  ...(roles.ventes ? ['prix' as const] : []),
  ...(roles.ventes && (roles.marge || roles.cout) ? ['cout' as const] : []),
  'quantite',
]

/** Les totaux d'aujourd'hui, une entrée par valeur de la catégorie. Les cases vides comptent aussi : le total reste celui du fichier. */
export function basesDe(cube: Cube, dimension: string, roles: Roles): Base[] {
  const d = cube.dimensions.find(x => x.id === dimension)
  if (!d) return []
  const groupes = (id: string | null) => id ? regrouper(cube, id, dimension, { valeurs: {}, periode: null }) : null
  const v = groupes(roles.ventes), m = groupes(roles.marge), c = groupes(roles.cout)
  return [...regrouper(cube, 'rows', dimension, { valeurs: {}, periode: null })].map(([i, { lignes }]) => {
    const ventes = v ? v.get(i)?.somme ?? 0 : null
    const cout = c ? c.get(i)?.somme ?? 0 : ventes !== null && m ? ventes - (m.get(i)?.somme ?? 0) : null
    const remplies = [v, m, c].flatMap(g => g ? [g.get(i)?.remplies ?? 0] : [])
    return {
      i: i!, nom: i === d.empty ? 'Case vide' : d.values[i!]!.label, lignes, ventes, cout,
      valeur: m ? m.get(i)?.somme ?? 0 : ventes !== null ? ventes - (cout ?? 0) : cout ?? 0,
      incompletes: Math.max(...remplies) - Math.min(...remplies),
    }
  }).sort((a, b) => b.valeur - a.valeur || a.i - b.i)
}

const k = (pourcent: number) => 1 + pourcent / 100
/** Le total simulé. Sans réglage, exactement celui du fichier. */
export function simuler(b: Base, r: Reglage = NEUTRE): number {
  if (neutre(r)) return b.valeur
  if (b.ventes !== null && b.cout !== null) return (b.ventes * k(r.prix) - b.cout * k(r.cout)) * k(r.quantite)
  return b.valeur * (b.ventes !== null ? k(r.prix) : 1) * k(r.quantite)
}

/** Le changement de prix, en %, qui ramène la marge à zéro avec les coûts réglés. */
export function equilibre(b: Base, r: Reglage = NEUTRE): number | null {
  if (b.ventes === null || b.cout === null || b.ventes <= 0) return null
  return (b.cout * k(r.cout) / b.ventes - 1) * 100
}

/** Quantités qu'on peut perdre, en %, avant de faire moins bien qu'aujourd'hui avec ce prix et ce coût. */
export function perteSupportee(b: Base, r: Reglage): number | null {
  const sans = simuler(b, { ...r, quantite: 0 })
  return b.valeur > 0 && sans > b.valeur ? (1 - b.valeur / sans) * 100 : null
}

/* --- Le scénario tient dans l'adresse : catégorie, colonnes, puis un réglage par valeur. --- */
export function ecrireScenario(s: Scenario): string | undefined {
  const reglages = Object.entries(s.reglages).filter(([, r]) => !neutre(r))
  if (!reglages.length) return undefined
  return [s.dimension, [s.roles.ventes, s.roles.marge, s.roles.cout].map(x => x ?? '').join('.'), ...reglages.map(([i, r]) => [i, r.prix, r.cout, r.quantite].join('.'))].join('~')
}

/** Null si l'adresse ne correspond pas à ce fichier : elle a pu être modifiée ou coupée. */
export function lireScenario(cube: Cube, texte: unknown): Scenario | null {
  if (typeof texte !== 'string') return null
  const [dimension = '', colonnes = '', ...suite] = texte.split('~')
  const d = cube.dimensions.find(x => x.id === dimension), ids = colonnes.split('.'), connues = new Set(additives(cube).map(m => m.id))
  const donnees = ids.filter(Boolean)
  if (!d || ids.length !== 3 || !donnees.length || new Set(donnees).size !== donnees.length || donnees.some(id => !connues.has(id))) return null
  const [ventes, marge, cout] = ids.map(id => id || null) as [string | null, string | null, string | null]
  const reglages: Scenario['reglages'] = {}
  for (const morceau of suite) {
    const nombres = morceau.split('.').map(Number), [i, prix, cout2, quantite] = nombres as [number, number, number, number]
    const r = { prix, cout: cout2, quantite }
    const juste = nombres.length === 4 && nombres.every(Number.isInteger) && i >= 0 && i <= d.empty
      && (Object.keys(BORNES) as Levier[]).every(l => r[l] >= BORNES[l][0] && r[l] <= BORNES[l][1])
    if (juste) reglages[i] = r
  }
  return { dimension, roles: { ventes, marge, cout: marge ? null : cout }, reglages }
}

export const pourcent = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)}\u00a0%`
/** « prix +21 %, quantités −10 % ». */
export function direReglage(r: Reglage): string {
  if (r.quantite === -100) return 'arrêt'
  return [r.prix && `prix ${pourcent(r.prix)}`, r.cout && `coûts ${pourcent(r.cout)}`, r.quantite && `quantités ${pourcent(r.quantite)}`].filter(Boolean).join(', ')
}
