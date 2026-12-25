/* Résultats réels du moteur sur des données fictives, écrits par scripts/demo.py. */
import apercuJson from '~/data/preview.json'
import correctionsJson from '~/data/corrections.json'
import cubeJson from '~/data/cube.json'
import fichiersJson from '~/data/fichiers.json'
import resultatJson from '~/data/result.json'
import type { Cube } from './cube'
import { lier } from './nombres'

export type Niveau = 'high' | 'medium' | 'low'
export interface Qualite { score: number, completeness: number, validity: number, consistency: number, uniqueness: number }
export interface Correction {
  id: string, title: string, reason: string, count: number, safe: boolean, column: number | null
  examples: { row: number, value: string | null, suggestion: string | null }[]
  options: { method: string, label: string, value: string | null }[]
}
export interface Decision {
  id: string, finding: string, title: string, evidence: string, action: string, confidence: Niveau, reasons: string[]
  filter: { measure: string, dimension: string | null, value: string | null, period: [string, string] | null }
}
export interface Constat { id: string, kind: string, figures: { id: string, label: string, text: string }[] }
export interface Nuage { type: 'scatter', finding: string, sample: boolean, x: { label: string, unit: string | null }, y: { label: string, unit: string | null }, points: [number, number][] }
export interface Histogramme { type: 'histogram', measure: string, label: string, unit: string | null, bins: [number, number, number][] }
export interface Resultat {
  source: { name: string }, objective: string, rows: number, tests: number, message: string | null
  quality: { before: Qualite, after: Qualite }
  corrections: { journal: { id: string, title: string, status: 'applied' | 'refused' | 'not_answered', count: number }[] }
  decisions: Decision[], findings: Constat[], skipped: { subject: string, reason: string }[]
  dashboard: { charts: (Nuage | Histogramme | { type: 'line' | 'bar', measure: string })[] }
}

const propre = (donnees: unknown) => JSON.parse(lier(JSON.stringify(donnees)))

export const cube = cubeJson as unknown as Cube
export const resultatDemo = propre(resultatJson) as Resultat
export const corrections = propre(correctionsJson) as { quality: Qualite, corrections: Correction[] }
export const apercu = apercuJson as unknown as { rows: number, columns: { name: string, type: string, filled: number, distinct: number, unit: string | null }[], sample: { row: number, cells: (string | null)[] }[] }
export const fichiers = fichiersJson as Record<string, number>
export const NIVEAUX: Record<Niveau, string> = { high: 'élevée', medium: 'moyenne', low: 'faible' }
