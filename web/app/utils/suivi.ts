import { periode } from './nombres.ts'

/* Une décision suivie d'un fichier à l'autre. Tout est calculé par le moteur (engine/src/tamis_engine/followup.py). */
export type EtatSuivi = 'better' | 'worse' | 'stable' | 'few' | 'gone' | 'early'
export interface MesureSuivie {
  job_id: string, at: string, state: EtatSuivi, title: string, text: string, notes: string[], shared: boolean, rows: number
  start: string | null, end: string | null, before: number, after: number | null, rest_before: number | null, rest_after: number | null
  before_text: string, after_text: string | null, rest_before_text: string | null, rest_after_text: string | null
}
export interface Suivi {
  id: string, job_id: string, decision: string, title: string, note: string, since: string, direction: -1 | 1
  dimension: string, segment: string, text: string, created_at: string, checks: MesureSuivie[]
}

/** Vert ou rouge seulement si le groupe a bougé plus que le reste : sinon, la décision n'y est sans doute pour rien. */
export const tonDe = (m: MesureSuivie) => m.shared ? 'neutre' : m.state === 'better' ? 'bon' : m.state === 'worse' ? 'mauvais' : 'neutre'

/** « févr. 2026 », ou « janv. à mars 2026 ». Sans date dans le fichier, le jour de la mesure. */
export function momentDe(m: MesureSuivie): string {
  if (!m.start || !m.end) return `le ${periode(m.at.slice(0, 10), 'day')}`
  const court = (iso: string) => periode(iso, 'month', true), an = (iso: string) => iso.slice(0, 4)
  if (m.start.slice(0, 7) === m.end.slice(0, 7)) return `${court(m.end)} ${an(m.end)}`
  return `${court(m.start)}${an(m.start) === an(m.end) ? '' : ` ${an(m.start)}`} à ${court(m.end)} ${an(m.end)}`
}

export interface PointSuivi { nom: string, groupe: number | null, reste: number | null, texte: string, texteReste: string }
/** Le départ, puis chaque mesure qui a un chiffre. */
export function pointsDe(s: Pick<Suivi, 'checks'>): PointSuivi[] {
  const vus = s.checks.filter(m => m.after !== null)
  if (!vus.length) return []
  const d = vus[0]!
  return [
    { nom: 'Départ', groupe: d.before, reste: d.rest_before, texte: d.before_text, texteReste: d.rest_before_text ?? '' },
    ...vus.map(m => ({ nom: momentDe(m), groupe: m.after, reste: m.rest_after, texte: m.after_text!, texteReste: m.rest_after_text ?? '' })),
  ]
}

/** Deux étiquettes trop proches s'écartent de part et d'autre de leur milieu, sans sortir du cadre. */
export function ecarter(a: number, b: number, mini: number, haut: number, bas: number): [number, number] {
  if (Math.abs(a - b) >= mini) return [a, b]
  const milieu = Math.min(bas - mini / 2, Math.max(haut + mini / 2, (a + b) / 2))
  return a <= b ? [milieu - mini / 2, milieu + mini / 2] : [milieu + mini / 2, milieu - mini / 2]
}
