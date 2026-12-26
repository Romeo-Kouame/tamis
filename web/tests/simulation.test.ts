import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { type Cube, regrouper } from '../app/utils/cube.ts'
import { basesDe, devinerRoles, direReglage, ecrireScenario, equilibre, leviersDe, lireScenario, NEUTRE, perteSupportee, resultatDe, simuler } from '../app/utils/simulation.ts'

const cube = JSON.parse(readFileSync(new URL('../app/data/cube.json', import.meta.url), 'utf8')) as Cube
const total = (id: string) => regrouper(cube, id, null, { valeurs: {}, periode: null }).get(null)!.somme
const roles = devinerRoles(cube), bases = basesDe(cube, 'd2', roles)
const savon = bases.find(b => b.nom === 'Savon parfumé')!
const proche = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-6 * Math.max(1, Math.abs(b)), `${a} ≠ ${b}`)
/* Un petit cube : une ligne par valeur, une colonne par mesure. */
const petit = (mesures: [string, number[], string?][], role: 'sum' | 'mean' = 'sum'): Cube => ({
  period: null, time_label: null, periods: [],
  dimensions: [{ id: 'd0', label: 'Produit', values: [{ label: 'A' }, { label: 'B' }], empty: 2, others: 0 }],
  measures: mesures.map(([label, , unit], i) => ({ id: `m${i}`, label, role, unit: unit ?? null, value: null })),
  cells: { t: [null, null], d: [[0, 1]], n: [1, 1], m: mesures.map(([, sum]) => ({ sum, count: [1, 1] })) },
})

test('les colonnes sont reconnues par leur nom', () => {
  assert.deepEqual(roles, { ventes: 'm6', marge: 'm7', cout: null })
  assert.equal(resultatDe(cube, roles)!.nom, 'Marge')
  assert.deepEqual(leviersDe(roles), ['prix', 'cout', 'quantite'])
  const c = petit([['Recettes', [100, 50], 'eur'], ['Coût d\'achat', [70, 60], 'eur']]), r = devinerRoles(c)
  assert.deepEqual(r, { ventes: 'm0', marge: null, cout: 'm1' })
  assert.deepEqual(basesDe(c, 'd0', r).map(b => b.valeur), [30, -10])
})

test('dans le doute, aucun lien n\'est inventé', () => {
  // La « marge » dépasse les « ventes » : seules les quantités restent réglables.
  assert.deepEqual(leviersDe(devinerRoles(petit([['Total', [10, 10]], ['Marge', [100, 100]]]))), ['quantite'])
  assert.equal(devinerRoles(petit([['Total', [10, 10], 'eur'], ['Marge', [5, 5], 'usd']])).ventes, null)
  assert.equal(devinerRoles(petit([['Quantité vendue', [10, 10]], ['Marge', [5, 5]]])).ventes, null)
  // Rien ne s'additionne : pas de simulateur.
  assert.equal(resultatDe(petit([['Note', [4, 5]]], 'mean'), devinerRoles(petit([['Note', [4, 5]]], 'mean'))), null)
})

test('sans réglage, le total est celui du fichier', () => {
  for (const d of cube.dimensions) proche(basesDe(cube, d.id, roles).reduce((s, b) => s + simuler(b), 0), total('m7'))
  proche(savon.valeur, -1024179)
})

test('arrêter le savon retire exactement sa perte', () => {
  const apres = bases.reduce((s, b) => s + simuler(b, b === savon ? { ...NEUTRE, quantite: -100 } : NEUTRE), 0)
  proche(apres, total('m7') + 1024179)
})

test('au prix d\'équilibre, la marge est nulle, quelles que soient les quantités', () => {
  const p = equilibre(savon)!
  proche(p, 1024179 / savon.ventes! * 100)
  proche(simuler(savon, { prix: p, cout: 0, quantite: 40 }), 0)
  proche(simuler(savon, { prix: equilibre(savon, { prix: 0, cout: 10, quantite: 0 })!, cout: 10, quantite: 0 }), 0)
  assert.equal(equilibre({ ...savon, ventes: 0 }), null)
})

test('la perte de clients supportée ramène à la marge d\'aujourd\'hui', () => {
  const riz = bases.find(b => b.valeur > 0)!, r = { prix: 10, cout: 0, quantite: 0 }
  proche(simuler(riz, { ...r, quantite: -perteSupportee(riz, r)! }), riz.valeur)
  assert.equal(perteSupportee(savon, r), null)
  assert.equal(perteSupportee(riz, { prix: -5, cout: 0, quantite: 0 }), null)
})

test('le scénario survit à l\'adresse, et une adresse abîmée est ignorée', () => {
  const s = { dimension: 'd2', roles, reglages: { 2: { prix: 21, cout: 0, quantite: -10 }, 4: { ...NEUTRE } } }
  const texte = ecrireScenario(s)!
  assert.equal(encodeURIComponent(texte), texte)
  assert.deepEqual(lireScenario(cube, texte), { ...s, reglages: { 2: s.reglages[2] } })
  assert.equal(ecrireScenario({ ...s, reglages: {} }), undefined)
  for (const faux of [undefined, '', 'd9~m6.m7.~2.1.0.0', 'd2~m6.m6.~2.1.0.0', 'd2~r8_1.m7.~2.1.0.0', 'd2~..~2.1.0.0', ['d2']]) assert.equal(lireScenario(cube, faux), null)
  for (const faux of ['99.1.0.0', '2.999.0.0', '2.x.0.0', '2.1.0', '-1.1.0.0']) assert.deepEqual(lireScenario(cube, `d2~m6.m7.~${faux}`)!.reglages, {})
})

test('un réglage se dit en clair', () => {
  assert.equal(direReglage({ prix: 21, cout: 0, quantite: -10 }), 'prix +21\u00a0%, quantités −10\u00a0%')
  assert.equal(direReglage({ prix: 5, cout: 0, quantite: -100 }), 'arrêt')
})
