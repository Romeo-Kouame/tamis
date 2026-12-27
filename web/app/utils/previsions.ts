/* La suite probable d'une mesure, dite en une phrase. Le calcul et sa marge viennent du serveur ; ici, on les raconte. */
import type { MesurePrevue, Previsions } from './cube.ts'
import { ecrireMesure } from './comprendre.ts'
import { EFFECTIF } from './cube.ts'
import { compter, lier, periode } from './nombres.ts'

const UNITES: Record<string, [string, string]> = { day: ['jour', 'jours'], week: ['semaine', 'semaines'], month: ['mois', 'mois'], year: ['an', 'ans'] }
const nommer = (m: MesurePrevue) => m.id === EFFECTIF.id ? 'le nombre de lignes' : m.role === 'rate' ? `la part « ${m.value ?? 'Oui'} »` : `« ${m.label} »`
const majuscule = (t: string) => t[0]!.toUpperCase() + t.slice(1)

/** Trois chiffres suffisent : une prévision au franc près ferait croire à une certitude. */
export function arrondir(v: number): number {
  if (!v) return 0
  const pas = 10 ** (Math.floor(Math.log10(Math.abs(v))) - 2)
  return Number((Math.round(v / pas) * pas).toPrecision(12))
}
const ecrire = (m: MesurePrevue, v: number) => ecrireMesure(m, m.role === 'rate' ? Math.round(v * 100) / 100 : arrondir(v))
/** « en mars 2026 », « la semaine du 03/03/2026 ». */
export const moment = (iso: string, unite: string) => unite === 'day' ? `le ${periode(iso, unite)}` : unite === 'week' ? `la ${periode(iso, unite)}` : `en ${periode(iso, unite)}`

const RAISONS: Record<NonNullable<MesurePrevue['reason']>, (m: MesurePrevue, p: Previsions) => { phrase: string, detail: string }> = {
  short: (_, p) => ({
    phrase: 'Pas encore assez de recul pour prévoir.',
    detail: `Il faut au moins ${compter(p.needed, ...UNITES[p.unit]!)} ${p.unit === 'week' ? 'entières' : 'entiers'} pour mesurer une marge d'erreur. Votre fichier en compte ${p.periods}. Réunissez plusieurs fichiers pour remonter plus loin.`,
  }),
  flat: m => ({ phrase: `${majuscule(nommer(m))} ne bouge pas : il n'y a rien à prévoir.`, detail: 'Toutes les périodes ont la même valeur.' }),
  erratic: m => ({
    phrase: `${majuscule(nommer(m))} varie trop pour être prévu honnêtement.`,
    detail: 'Tamis a essayé trois façons de prolonger la courbe sur votre passé. Aucune ne tombe assez près : la fourchette serait trop large pour décider.',
  }),
  gaps: m => ({ phrase: `Il manque des périodes pour prévoir ${nommer(m)}.`, detail: 'Certaines n\'ont aucune valeur dans votre fichier. Une courbe trouée ne se prolonge pas.' }),
}

const METHODES: Record<NonNullable<MesurePrevue['method']>, (unite: string) => string> = {
  level: () => 'Tamis prolonge le niveau des dernières périodes : aucune hausse ni baisse n\'est assez régulière pour compter dessus.',
  trend: () => 'Tamis prolonge le mouvement des dernières périodes, de moins en moins fort.',
  season: u => u === 'day' ? 'Tamis reprend le même jour des quatre dernières semaines.' : 'Tamis reprend le même mois de l\'année d\'avant, corrigé de ce qui a changé depuis.',
}

export interface Prevision { phrase: string, detail: string, points: { quand: string, valeur: string, bas: string, haut: string }[] }
export function direPrevision(p: Previsions, m: MesurePrevue): Prevision {
  if (!m.points || !m.method) {
    const r = RAISONS[m.reason ?? 'short'](m, p)
    return { phrase: lier(r.phrase), detail: lier(r.detail), points: [] }
  }
  const points = m.points.map(([v, bas, haut], i) => ({ quand: periode(p.ahead[i]!, p.unit), valeur: ecrire(m, v), bas: ecrire(m, bas), haut: ecrire(m, haut) }))
  const un = points[0]!
  return {
    points,
    phrase: lier(`${majuscule(moment(p.ahead[0]!, p.unit))}, ${nommer(m)} devrait être autour de ${un.valeur}, entre ${un.bas} et ${un.haut}.`),
    detail: `${METHODES[m.method](p.unit)} Essayée ${compter(m.tests ?? 0, 'fois', 'fois')} sur votre passé, cette façon de faire donne la fourchette : la vraie valeur y tombe environ 8 fois sur 10.`,
  }
}
/** Celle qu'on ouvre d'abord : la mesure demandée, sinon la première qui se prévoit. */
export const mesurePrevue = (p: Previsions, id: string) =>
  p.measures.find(m => m.id === id) ?? p.measures.find(m => m.id !== EFFECTIF.id && m.points) ?? p.measures.find(m => m.points) ?? p.measures[0]!
