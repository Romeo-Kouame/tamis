import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import type { Cube } from '../app/utils/cube.ts'
import { estFeuille, fichierColle, MAX_OCTETS, refusFichier } from '../app/utils/envoi.ts'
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

test('tous les formats lus par le serveur sont acceptés', () => {
  for (const name of ['v.tsv', 'v.txt', 'v.ods', 'v.JSON']) assert.equal(refusFichier({ name, size: 10 }), '')
})
test('un tableau copié devient un fichier, une phrase non', async () => {
  const f = fichierColle('ville\tprix\r\nMan\t3\r\n')!
  assert.equal(await f.text(), 'ville\tprix\r\nMan\t3\n')
  assert.ok(fichierColle('ville;prix\nMan;3'))
  assert.equal(fichierColle('Bonjour, voici mes ventes'), undefined)
  assert.equal(fichierColle('Une liste\nsans colonne\ndu tout'), undefined)
})
test('seul un lien de feuille Google est accepté', () => {
  const id = '1AbCdEfGhIjKlMnOpQrStUvWxYz'
  for (const l of [`https://docs.google.com/spreadsheets/d/${id}/edit#gid=0`, ` https://docs.google.com/spreadsheets/u/0/d/${id} `, `https://docs.google.com/spreadsheets/d/e/${id}/pubhtml`]) assert.ok(estFeuille(l))
  for (const l of [`https://docs.google.com/document/d/${id}`, `https://docs.google.com.exemple.org/spreadsheets/d/${id}`, 'https://exemple.org']) assert.ok(!estFeuille(l))
})
