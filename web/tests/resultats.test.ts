import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { type Cube, regrouper } from '../app/utils/cube.ts'
import { exemplesQuestions } from '../app/utils/exemples.ts'
import { adresseMesuree } from '../app/utils/mesure.ts'
import { dateLongue } from '../app/utils/nombres.ts'

const lire = (chemin: string) => JSON.parse(readFileSync(new URL(chemin, import.meta.url), 'utf8'))
const cube = lire('../app/data/cube.json') as Cube

test('les exemples de questions citent les colonnes du fichier', () => {
  const exemples = exemplesQuestions(cube)
  assert.equal(exemples.length, 3)
  assert.ok(exemples[0]!.startsWith(cube.dimensions[0]!.label))
  assert.deepEqual(exemplesQuestions({ ...cube, measures: [] }), ['Combien de lignes ?'])
})

test('l\'étude de cas dit vrai : le savon coûte plus d\'un million', () => {
  const produit = cube.dimensions.find(d => d.label === 'Produit')!, marge = cube.measures.find(m => m.label === 'Marge')!
  const place = produit.values.findIndex(v => v.label === 'Savon parfumé')
  const groupes = regrouper(cube, marge.id, produit.id, { valeurs: {}, periode: null })
  assert.ok(groupes.get(place)!.somme < -1_000_000)
  assert.equal([...groupes.values()].filter(g => g.somme < 0).length, 1)
})

test('ni un résultat partagé ni une comparaison n\'entrent dans la mesure des visites', () => {
  const site = 'https://tamis.exemple'
  for (const prive of ['/partage', '/partage/', '/partage#partage_secret', '/comparer?avant=1&apres=2']) assert.equal(adresseMesuree(site + prive), null)
  assert.equal(adresseMesuree(`${site}/etude-de-cas`), `${site}/etude-de-cas`)
})

test('le premier du mois s\'écrit « 1er »', () => {
  assert.equal(dateLongue('2026-12-01T12:00:00Z'), '1er décembre 2026')
  assert.equal(dateLongue('2026-12-11T12:00:00Z'), '11 décembre 2026')
})
