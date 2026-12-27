/* Les lignes derrière un chiffre. Le serveur les cherche pour une analyse ; pour la démo, le navigateur le fait lui-même, de la même façon. */
import { type Choix, type Cube, type Dimension, EFFECTIF, type Mesure } from './cube.ts'

export type Ordre = 'file' | 'high' | 'low'
/** Ce qu'on envoie au serveur : POST /v1/jobs/{id}/rows. */
export interface QuestionLignes {
  measure: string, filters: Record<string, (string | null)[]>, start?: string, end?: string
  from_day?: string, to_day?: string, weekday?: number, hour?: number, order?: Ordre, offset?: number, limit?: number
}
export interface PageLignes { total: number, /** Celles où la mesure n'est pas vide. */ filled: number, value: number | null, rows: (string | number | boolean | null)[][] }
/** Un chiffre affiché, et de quoi retrouver ses lignes. Une différence en a deux : avant et après. */
export interface DemandeLignes { titre: string, volets: { nom: string, question: QuestionLignes }[] }

/** Les lignes d'une valeur : son nom, ou null pour les cases vides. */
export const nomBrut = (d: Dimension, i: number) => i === d.empty ? null : d.values[i]!.label

/** La sélection du tableau de bord, écrite avec les vrais noms. */
export function questionDe(cube: Cube, mesure: Pick<Mesure, 'id'>, choix: Choix): QuestionLignes {
  const filters = Object.fromEntries(cube.dimensions.flatMap((d) => {
    const v = choix.valeurs[d.id]
    return v?.length ? [[d.id, v.map(i => nomBrut(d, i))]] : []
  }))
  const p = choix.periode
  return { measure: mesure.id, filters, ...p && { start: cube.periods[p[0]], end: cube.periods[p[1]] } }
}

/** Les lignes d'une décision. Null si elle ne vise aucun groupe : ce serait tout le fichier. */
export function lignesDecision(cube: Cube, d: { title: string, filter: { measure: string, dimension: string | null, value: string | null, period: [string, string] | null } }): DemandeLignes | null {
  const { measure, dimension, value, period } = d.filter
  if (!dimension || value === null || !cube.rows?.columns.some(c => c.id === `c${dimension.slice(1)}`)) return null
  return { titre: d.title, volets: [{ nom: value, question: { measure: cube.measures.some(m => m.id === measure) ? measure : EFFECTIF.id, filters: { [dimension]: [value] }, ...period && cube.periods.includes(period[0]) && cube.periods.includes(period[1]) ? { start: period[0], end: period[1] } : {} } }] }
}

const exact = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 6 })
/** Une case telle qu'elle est dans le fichier, sans arrondi. */
export function ecrireCase(v: string | number | boolean | null): string {
  if (v === null) return 'vide'
  if (typeof v === 'boolean') return v ? 'Oui' : 'Non'
  if (typeof v === 'number') return exact.format(v)
  const date = /^(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d))?/.exec(v)
  return date ? `${date[3]}/${date[2]}/${date[1]}${date[4] && `${date[4]}${date[5]}` !== '0000' ? ` ${date[4]}:${date[5]}` : ''}` : v
}

/** Les lignes de la démo, une liste par colonne. */
export type TableLignes = Record<string, (string | number | boolean | null)[]> & { n: number[], t: (string | null)[] }

const JOUR = 86_400_000
export const jourSemaine = (iso: string) => (new Date(`${iso.slice(0, 10)}T00:00:00Z`).getUTCDay() + 6) % 7
export const ajouterJours = (iso: string, n: number) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * JOUR).toISOString().slice(0, 10)
/** Le premier jour de la période qui contient cette date. */
export function debutPeriode(iso: string, unite: string | null) {
  if (unite === 'year') return `${iso.slice(0, 4)}-01-01`
  if (unite === 'month') return `${iso.slice(0, 7)}-01`
  return unite === 'week' ? ajouterJours(iso, -jourSemaine(iso)) : iso
}
/** Le dernier jour de la période qui commence à cette date. */
export function finPeriode(iso: string, unite: string | null) {
  if (unite === 'year') return `${iso.slice(0, 4)}-12-31`
  if (unite === 'month') return ajouterJours(debutPeriode(ajouterJours(iso, 31), 'month'), -1)
  return unite === 'week' ? ajouterJours(iso, 6) : iso
}

export function chercherLignes(cube: Cube, table: TableLignes, q: QuestionLignes): PageLignes {
  const colonnes = cube.rows!.columns, mesure = cube.measures.find(m => m.id === q.measure) ?? EFFECTIF
  const ecrit = (v: string | number | boolean | null) => typeof v === 'boolean' ? (v ? 'Oui' : 'Non') : v
  const filtres = Object.entries(q.filters).filter(([, v]) => v.length).map(([id, valeurs]) => {
    const d = cube.dimensions.find(x => x.id === id), autres = d?.others ? d.values.at(-1)!.label : undefined
    const nommees = new Set(d?.values.slice(0, d.others ? -1 : undefined).map(v => v.label))
    return { cases: table[`c${id.slice(1)}`]!, valeurs: new Set(valeurs), autres: valeurs.includes(autres!) ? nommees : null }
  })
  const garde = (i: number) => {
    const t = table.t[i]!
    for (const f of filtres) {
      const v = ecrit(f.cases[i]!) as string | null
      if (!f.valeurs.has(v) && !(f.autres && v !== null && !f.autres.has(v))) return false
    }
    if (q.start && (t === null || debutPeriode(t, cube.period) < q.start || debutPeriode(t, cube.period) > q.end!)) return false
    if (q.from_day && (t === null || t < q.from_day)) return false
    if (q.to_day && (t === null || t > q.to_day)) return false
    return q.weekday === undefined || (t !== null && jourSemaine(t) === q.weekday)
  }
  const gardees = table.n.map((_, i) => i).filter(garde)
  const source = table[`c${mesure.id.slice(1).split('_')[0]}`]
  const valeur = (i: number): number | null => {
    if (mesure.id === EFFECTIF.id) return 1
    const v = source![i]!
    return v === null ? null : mesure.value !== null ? Number(v === mesure.value) : Number(v)
  }
  const valeurs = gardees.map(valeur), remplies = valeurs.filter(v => v !== null), somme = remplies.reduce((a, b) => a + b, 0)
  let rangs = gardees.map((ligne, k) => ({ ligne, v: valeurs[k]! }))
  if (q.order === 'high' || q.order === 'low') {
    const sens = q.order === 'high' ? -1 : 1
    // Les cases vides à la fin, puis l'ordre du fichier.
    rangs = rangs.sort((a, b) => Number(a.v === null) - Number(b.v === null) || sens * (a.v! - b.v!) || a.ligne - b.ligne)
  }
  const debut = q.offset ?? 0
  return {
    total: gardees.length,
    filled: remplies.length,
    value: remplies.length ? (mesure.role === 'sum' ? somme : somme / remplies.length) : null,
    rows: rangs.slice(debut, debut + (q.limit ?? 50)).map(({ ligne }) => [table.n[ligne]!, ...colonnes.map(c => table[c.id]![ligne]!)]),
  }
}
