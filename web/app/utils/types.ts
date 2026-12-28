import { lier, nombre } from './nombres'

/* Formes échangées avec l'API et le moteur. */
export type Niveau = 'high' | 'medium' | 'low'
export interface Qualite { score: number, completeness: number, validity: number, consistency: number, uniqueness: number }
export interface Correction {
  id: string, kind: string, title: string, reason: string, count: number, safe: boolean, column: number | null
  examples: { row: number, value: string | null, suggestion: string | null }[]
  options: { method: string, label: string, value: string | null }[]
}
export interface Propositions { quality: Qualite, corrections: Correction[] }
export type Reponses = Record<string, { accept: boolean, method?: string }>
export interface Decision {
  id: string, finding: string, title: string, evidence: string, action: string, confidence: Niveau, reasons: string[]
  explanation: string | null
  /** Une autre mesure dit l'inverse. Absent des analyses anciennes. */
  mixed?: boolean
  /** Sens espéré dans les fichiers suivants. Vide si elle ne vise pas un groupe, absent des analyses d'avant le suivi. */
  follow?: -1 | 1 | null
  filter: { measure: string, dimension: string | null, value: string | null, period: [string, string] | null }
}
interface MesureConstat { id: string, label: string, role: string, unit: string | null, value: string | null }
export interface Constat { id: string, kind: string, measure: MesureConstat | null, other: MesureConstat | null, dimension: { id: string, label: string } | null, segment: string | null, figures: { id: string, label: string, text: string }[] }
export interface Histogramme { type: 'histogram', measure: string, label: string, unit: string | null, bins: [number, number, number][] }
export interface Entree { id: string, title: string, reason: string, status: 'applied' | 'refused' | 'not_answered', method?: string | null, count: number }
export interface Matrice {
  measures: { id: string, label: string }[]
  links: { a: string, b: string, state: 'linked' | 'none' | 'computed' | 'same', rows: number, pearson: number, spearman: number }[]
}
/** Des lignes tirées au hasard : t, d[catégorie][ligne] et v[mesure][ligne], rangés comme le cube. */
export interface Echantillon { rows: number, measures: { id: string, label: string, unit: string | null }[], t: (number | null)[], d: number[][], v: (number | null)[][] }
export interface Impact {
  flow: { received: number, removed: { id: string, title: string, count: number }[], kept: { corrected: boolean, complete: boolean, count: number }[] }
  map: { lines: number[], removed: number[], columns: { id: string, name: string, empty: number[], wrong: number[], empty_after: number[], wrong_after: number[] }[] }
}
export interface Resultat {
  /** « assembled » : plusieurs tableaux réunis avant l'analyse. */
  source: { name: string, assembled?: Assemblage | null }, objective: string, rows: number, tests: number, message: string | null
  answer: string | null, texts: 'ai' | 'standard'
  quality: { before: Qualite, after: Qualite }
  corrections: { pending: number, journal: Entree[] }
  decisions: Decision[], findings: Constat[], skipped: { subject: string, reason: string }[]
  columns: { id: string, name: string, type?: TypeColonne, /** Seulement pour une colonne calculée. */ formula?: string | null, total?: boolean | null }[]
  /* Absents des analyses terminées avant la phase 4 (25 décembre 2026). */
  cleaning?: Impact
  dashboard: { charts: (Histogramme | { type: 'line' | 'bar' | 'scatter', measure?: string })[], matrix?: Matrice | null, sample?: Echantillon | null }
}
export type TypeColonne = 'number' | 'date' | 'boolean' | 'category' | 'identifier' | 'text' | 'empty'
export interface Colonne {
  name: string, type: TypeColonne, filled: number, distinct: number, unit: string | null, sensitive: string | null
  readable: { number: number, date: number, boolean: number }
}
export interface Apercu { rows: number, sheet: string | null, columns: Colonne[], sample: { row: number, cells: (string | null)[] }[], assembled?: Assemblage | null }
export interface Assemblage { mode: 'stack' | 'join', files: string[], origin?: string, rows?: number, matched?: number, unused?: number }
export interface Croisement {
  id: string, main: number, main_column: string, other: number, other_column: string
  /** Lignes du premier tableau, et celles qui ont trouvé leur correspondance. « unused » : lignes du second jamais utilisées. */
  rows: number, matched: number, unused: number, added: string[], examples: string[], same_name: boolean
}
/** Les façons de réunir plusieurs tableaux, essayées par le serveur sur les vraies lignes. */
export interface Plan {
  recommended: 'stack' | 'join' | null, files: { name: string, sheet: string | null, rows: number, columns: string[] }[]
  stack: { rows: number, columns: { name: string, /** Les rangs des fichiers qui l'ont. */ files: number[] }[] } | null, join: Croisement[]
}
export interface Formule { name: string, formula: string, total?: boolean | null }
export interface FormuleEssayee { name: string, message: string | null, at: number, kind: 'number' | 'boolean' | 'category' | null, total: boolean | null, unit: string | null, examples: [number, string | number | boolean | null][] }

export type EtatTache = 'queued' | 'running' | 'awaiting_review' | 'completed' | 'failed' | 'expired'
export type EtapeTache = 'import' | 'diagnose' | 'propose' | 'clean' | 'analyze' | 'decide' | 'export'
export interface Tache {
  id: string, status: EtatTache, step: EtapeTache, waiting_for: 'sheet' | 'assembly' | 'types' | 'corrections' | null, position: number | null
  mode: 'review' | 'auto', objective: string, ai: boolean, file: { name: string, format: 'csv' | 'xlsx' | 'ods' | 'json', bytes: number }
  rows: number | null, quality: { before: number | null, after: number | null }, error: { code: string, message: string } | null
  /** Combien de fois elle a été refaite. */
  reruns?: number
  created_at: string, finished_at: string | null, expires_at: string | null
}
export interface Cle {
  id: string, name: string, prefix: string, daily_quota: number, used_today: number
  created_at: string, last_used_at: string | null, revoked_at: string | null
}

export const NIVEAUX: Record<Niveau, string> = { high: 'élevée', medium: 'moyenne', low: 'faible' }
export const TYPES: Record<TypeColonne, string> = { date: 'Date', category: 'Catégorie', number: 'Nombre', boolean: 'Oui ou non', identifier: 'Identifiant', text: 'Texte', empty: 'Vide' }
export const ETAPES_TACHE: Record<EtapeTache, string> = {
  import: 'Lecture du fichier', diagnose: 'Diagnostic', propose: 'Recherche des corrections', clean: 'Nettoyage',
  analyze: 'Analyse', decide: 'Décisions', export: 'Préparation des fichiers',
}

/** Les deux mesures d'une décision sur un lien, si l'échantillon contient les deux. */
export function lienProuve(res: Resultat, d: Decision): [string, string] | null {
  const f = d.finding.startsWith('correlation') ? res.findings.find(x => x.id === d.finding) : undefined
  const paire = [f?.measure?.id, f?.other?.id], ids = res.dashboard.sample?.measures.map(m => m.id) ?? []
  return paire.every(id => id && ids.includes(id)) ? paire as [string, string] : null
}

/** Un chiffre du bandeau de page. */
export interface Fait { valeur: number, nom: string, suite?: string }
export function faitsDe(res: Resultat): Fait[] {
  const sures = res.decisions.filter(d => d.confidence === 'high').length, recues = res.cleaning?.flow.received
  return [
    { valeur: res.rows, nom: res.rows > 1 ? 'lignes gardées' : 'ligne gardée', suite: recues ? `sur ${nombre(recues)}` : undefined },
    { valeur: res.quality.after.score, nom: 'qualité sur 100', suite: `${res.quality.before.score} avant` },
    { valeur: res.decisions.length, nom: res.decisions.length > 1 ? 'décisions' : 'décision', suite: sures ? `dont ${sures} de confiance élevée` : 'aucune de confiance élevée' },
  ]
}

/** Colle les guillemets à leur texte dans tout ce qui vient du moteur. */
export const propre = <T>(donnees: unknown) => JSON.parse(lier(JSON.stringify(donnees))) as T

/* --- Questions, comparaison et partage --- */
export interface ReponseQuestion {
  status: 'answered' | 'unknown', answer: string, basis: string | null, measure: string | null, by: string | null, order: string | null
  filters: Record<string, number[]>, between: [number, number] | null, items: { label: string | null, place: number | null, rows: number, value: number }[]
  notes: string[], ai: boolean, suggestions: string[]
}
export interface MesureComparee {
  label: string, role: 'sum' | 'mean' | 'rate', unit: string | null, value: string | null, before: number | null, after: number | null, change: number | null
  per_period: { before: number, after: number, change: number | null } | null
}
export interface Comparaison {
  before: { start: string | null, end: string | null }, after: { start: string | null, end: string | null }, period: string | null
  measures: MesureComparee[]
  dimensions: { label: string, values: { label: string, state: 'both' | 'new' | 'gone' | 'hidden_before' | 'hidden_after' }[], cells: [number | null, number | null][][] }[]
  only_before: string[], only_after: string[], warnings: string[], summary: string[]
}
export interface Partage { created_at: string, expires_at: string, comments: boolean }
export interface CompteVisiteur { id: string, email: string, daily_quota: number, used_today: number, created_at: string, last_used_at: string | null, blocked: boolean }
export interface Comptes { used_today: number, daily_limit: number, accounts: CompteVisiteur[] }
/** Les choix retenus d'un fichier semblable, à proposer pour la validation en cours. */
export interface Modele { id: string, file_name: string, updated_at: string, columns: Record<string, TypeColonne>, sensitive: string[], corrections: Record<string, { accept: boolean, method: string | null }>, computed?: Formule[] }
/** Une erreur survenue chez un visiteur, sans rien qui dise chez qui. */
export interface ErreurSite { id: string, message: string, place: string, page: string, browser: string, times: number, first_seen: string, last_seen: string }
export interface MessageRecu { id: string, name: string, email: string, body: string, created_at: string }
export interface Inscrit { email: string, created_at: string }
/** Les réponses de l'assistant sur les derniers jours, et les questions transmises. */
export interface BilanAssistant {
  days: number, answered: number, unknown: number, passages: number, useful: number, useless: number
  weak: { title: string, place: string, useful: number, useless: number }[]
  questions: { id: string, question: string, reason: 'unknown' | 'useless', created_at: string }[]
}
export interface Annonce { id: string, text: string, link: string | null, starts_at: string, ends_at: string }
interface Chiffre { now: number, before: number | null }
export interface JourCompte { day: string, visits: number, jobs: number, keys: number, accounts: number }
/** Le tableau de bord du propriétaire. */
export interface VueEnsemble {
  days: number, since: string, visits: Chiffre, jobs: Chiffre, keys: Chiffre, accounts: Chiffre, own_jobs: number
  daily: JourCompte[], previous: JourCompte[]
  todo: { key_requests: number, messages: number, errors: number, questions: number }
  funnel: { visits: number, asked: number, granted: number, active: number }
  sources: { source: string, visits: number }[], sources_since: string | null
  health: { completed: number, failed: number, waiting: number, seconds: number | null }
  ai: { calls: number, max_calls: number, tokens: number, max_tokens: number } | null
  owner: { created_at: string, connected_at: string | null }
}
export interface DemandeCle { id: string, name: string, email: string, reason: string, created_at: string }
