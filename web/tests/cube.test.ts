/* Le navigateur doit trouver les mêmes totaux que DuckDB. Attendus écrits par scripts/demo.py. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { type Cube, graduer, regrouper, valeurDe } from '../app/utils/cube.ts'
import { nombre } from '../app/utils/nombres.ts'

const lire = (chemin: string) => JSON.parse(readFileSync(new URL(chemin, import.meta.url), 'utf8'))
const cube = lire('../app/data/cube.json') as Cube
const attendus = lire('./cube.attendu.json') as { measure: string, filters: Record<string, number[]>, between: [number, number] | null, expected: [number, number, number] }[]

test('mêmes totaux que DuckDB sur 40 sélections', () => {
  assert.equal(attendus.length, 40)
  for (const a of attendus) {
    const g = regrouper(cube, a.measure, null, { valeurs: a.filters, periode: a.between }).get(null) ?? { lignes: 0, somme: 0, remplies: 0 }
    const [lignes, somme, remplies] = a.expected
    assert.equal(g.lignes, lignes)
    assert.equal(g.remplies, remplies)
    assert.ok(Math.abs(g.somme - somme) < 1e-6 * Math.max(1, Math.abs(somme)), JSON.stringify(a))
  }
})

test('les groupes redonnent le total', () => {
  const vide = { valeurs: {}, periode: null }
  for (const par of ['t', ...cube.dimensions.map(d => d.id)]) {
    const somme = [...regrouper(cube, 'rows', par, vide).values()].reduce((s, g) => s + g.lignes, 0)
    assert.equal(somme, regrouper(cube, 'rows', null, vide).get(null)!.lignes)
  }
})

test('sélection sans donnée', () => {
  assert.equal(valeurDe('mean', undefined), null)
  assert.equal(valeurDe('mean', { lignes: 2, somme: 0, remplies: 0 }), null)
})

test('nombres écrits comme dans le moteur', () => {
  assert.deepEqual([1234567.8, 12.5, 0.01234, -3, 0, 100.04].map(v => nombre(v)), ['1\u00a0234\u00a0568', '12,5', '0,0123', '−3', '0', '100'])
  assert.equal(nombre(-4764, 'fcfa'), '−4\u00a0764\u00a0FCFA')
})

test('graduations', () => {
  assert.deepEqual(graduer(0, 130), [0, 50, 100, 150])
  assert.deepEqual(graduer(-90, 310), [-100, 0, 100, 200, 300, 400])
})
