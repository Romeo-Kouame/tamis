import { lier } from './nombres'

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
  filter: { measure: string, dimension: string | null, value: string | null, period: [string, string] | null }
}
export interface Constat { id: string, kind: string, figures: { id: string, label: string, text: string }[] }
export interface Nuage { type: 'scatter', finding: string, sample: boolean, x: { label: string, unit: string | null }, y: { label: string, unit: string | null }, points: [number, number][] }
export interface Histogramme { type: 'histogram', measure: string, label: string, unit: string | null, bins: [number, number, number][] }
export interface Entree { id: string, title: string, status: 'applied' | 'refused' | 'not_answered', count: number }
export interface Resultat {
  source: { name: string }, objective: string, rows: number, tests: number, message: string | null
  answer: string | null, texts: 'ai' | 'standard'
  quality: { before: Qualite, after: Qualite }
  corrections: { pending: number, journal: Entree[] }
  decisions: Decision[], findings: Constat[], skipped: { subject: string, reason: string }[]
  dashboard: { charts: (Nuage | Histogramme | { type: 'line' | 'bar', measure: string })[] }
}
export type TypeColonne = 'number' | 'date' | 'boolean' | 'category' | 'identifier' | 'text' | 'empty'
export interface Colonne {
  name: string, type: TypeColonne, filled: number, distinct: number, unit: string | null, sensitive: string | null
  readable: { number: number, date: number, boolean: number }
}
export interface Apercu { rows: number, sheet: string | null, columns: Colonne[], sample: { row: number, cells: (string | null)[] }[] }

export type EtatTache = 'queued' | 'running' | 'awaiting_review' | 'completed' | 'failed' | 'expired'
export type EtapeTache = 'import' | 'diagnose' | 'propose' | 'clean' | 'analyze' | 'decide' | 'export'
export interface Tache {
  id: string, status: EtatTache, step: EtapeTache, waiting_for: 'sheet' | 'types' | 'corrections' | null, position: number | null
  mode: 'review' | 'auto', objective: string, ai: boolean, file: { name: string, format: string, bytes: number }
  rows: number | null, quality: { before: number | null, after: number | null }, error: { code: string, message: string } | null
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

/** Colle les guillemets à leur texte dans tout ce qui vient du moteur. */
export const propre = <T>(donnees: unknown) => JSON.parse(lier(JSON.stringify(donnees))) as T
