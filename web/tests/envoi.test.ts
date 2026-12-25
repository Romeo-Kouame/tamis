import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import type { Cube } from '../app/utils/cube.ts'
import { MAX_OCTETS, refusFichier } from '../app/utils/envoi.ts'
import { preuveDe } from '../app/utils/preuve.ts'
import type { Decision } from '../app/utils/types.ts'

test('le fichier est contrôlé avant tout envoi', () => {
  assert.equal(refusFichier({ name: 'Ventes.CSV', size: 10 }), '')
  assert.equal(refusFichier({ name: 'v.xlsx', size: MAX_OCTETS }), '')
  assert.match(refusFichier({ name: 'v.xlsx', size: MAX_OCTETS + 1 }), /trop lourd/)
  assert.match(refusFichier({ name: 'v.csv', size: 0 }), /vide/)
  assert.match(refusFichier({ name: 'v.xls', size: 10 }), /\.xlsx/)
  assert.match(refusFichier({ name: 'v.csv.exe', size: 10 }), /Format/)
})

const lire = (chemin: string) => JSON.parse(readFileSync(new URL(chemin, import.meta.url), 'utf8'))
const cube = lire('../app/data/cube.json') as Cube
const decisions = lire('../app/data/result.json').decisions as Decision[]

test('la preuve redonne les totaux du moteur', () => {
  const p = preuveDe(cube, decisions[0]!)!
  assert.equal(p.series.filter(s => s.vise).length, 1)
  assert.equal(p.series.find(s => s.vise)!.nom, 'Savon parfumé')
  for (const s of p.series) assert.ok(Math.abs(s.valeurs.reduce<number>((t, v) => t + v!, 0) - s.total) < 1e-6 * Math.abs(s.total))
})
test('une part ne s\'invente pas quand une période est vide', () => {
  const taux = decisions.find(d => d.filter.measure.startsWith('r') && d.filter.dimension)!
  const p = preuveDe(cube, taux)!
  assert.equal(p.mesure.role, 'rate')
  assert.ok(p.series.every(s => s.valeurs.every(v => v === null || (v >= 0 && v <= 1))))
})
test('pas de preuve dessinée sans catégorie', () => {
  assert.equal(preuveDe(cube, decisions.find(d => !d.filter.dimension)!), null)
})
