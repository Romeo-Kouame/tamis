import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { MesureSuivie } from '../app/utils/suivi.ts'
import { ecarter, momentDe, pointsDe, tonDe } from '../app/utils/suivi.ts'

const mesure = (plus: Partial<MesureSuivie> = {}): MesureSuivie => ({
  job_id: 'a', at: '2026-03-02T10:00:00Z', state: 'better', title: '', text: '', notes: [], shared: false, rows: 60,
  start: '2026-02-01', end: '2026-02-28', before: 10, after: 20, rest_before: 30, rest_after: 31,
  before_text: '10', after_text: '20', rest_before_text: '30', rest_after_text: '31', ...plus,
})

test('le vert et le rouge sont réservés à un groupe qui bouge plus que le reste', () => {
  assert.equal(tonDe(mesure()), 'bon')
  assert.equal(tonDe(mesure({ state: 'worse' })), 'mauvais')
  for (const m of [{ shared: true }, { state: 'worse' as const, shared: true }, { state: 'stable' as const }, { state: 'few' as const }, { state: 'gone' as const }]) assert.equal(tonDe(mesure(m)), 'neutre')
})

test('une période se nomme en mois, un fichier sans date par le jour de la mesure', () => {
  assert.equal(momentDe(mesure()), 'févr. 2026')
  assert.equal(momentDe(mesure({ start: '2026-01-01', end: '2026-03-31' })), 'janv. à mars 2026')
  assert.equal(momentDe(mesure({ start: '2025-12-01', end: '2026-01-31' })), 'déc. 2025 à janv. 2026')
  assert.equal(momentDe(mesure({ start: null, end: null })), 'le 02/03/2026')
})

test('la courbe part du départ et saute les mesures sans chiffre', () => {
  assert.deepEqual(pointsDe({ checks: [] }), [])
  assert.deepEqual(pointsDe({ checks: [mesure({ after: null, state: 'gone' })] }), [])
  assert.deepEqual(pointsDe({ checks: [mesure(), mesure({ after: null }), mesure({ rest_after: null })] }).map(p => [p.nom, p.groupe, p.reste]), [['Départ', 10, 30], ['févr. 2026', 20, 31], ['févr. 2026', 20, null]])
})

test('les étiquettes voisines ne se chevauchent pas', () => {
  assert.deepEqual(ecarter(10, 80, 20, 0, 100), [10, 80])
  assert.deepEqual(ecarter(50, 52, 20, 0, 100), [41, 61])
  assert.deepEqual(ecarter(52, 50, 20, 0, 100), [61, 41])
  assert.deepEqual(ecarter(2, 2, 20, 0, 100), [0, 20])
  assert.deepEqual(ecarter(99, 100, 20, 0, 100), [80, 100])
})
