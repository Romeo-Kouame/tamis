import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import type { Cube } from '../app/utils/cube.ts'
import { force, grouper, lireGroupes, lireLien, lireRepartition, quantile, situer } from '../app/utils/lecture.ts'
import { estMot } from '../app/utils/lexique.ts'
import { lireCsv, lireXlsx, observer, proposer, questionsPour } from '../app/utils/proposer.ts'
import { dire, resumer } from '../app/utils/resume.ts'
import type { Correction, Resultat } from '../app/utils/types.ts'

const lire = <T>(nom: string) => JSON.parse(readFileSync(new URL(`../app/data/${nom}.json`, import.meta.url), 'utf8')) as T
const simple = (t: string) => t.replace(/[\u00a0\u202f]/g, ' ')
const cube = lire<Cube>('cube'), resultat = lire<Resultat>('result')
const FCFA = { label: 'Marge', unit: 'fcfa' }

test('le résumé raconte la démo avec ses vrais chiffres', () => {
  const passages = resumer(cube, resultat).map(p => simple(p.texte))
  assert.match(passages[0]!, /1 221 lignes, de janvier 2025 à décembre 2025/)
  assert.match(passages.join(' '), /Montant/)
  assert.match(passages.at(-1)!, /99 sur 100, contre 96 à la réception/)
  assert.ok(passages.every(p => !/NaN|undefined|Infinity|null/.test(p)))
})
test('le résumé tient avec un fichier sans mesure, sans catégorie ni date', () => {
  const vide = { ...cube, measures: [], dimensions: [], periods: [], period: null, rows: cube.rows } as unknown as Cube
  const passages = resumer(vide, { ...resultat, decisions: [], cleaning: null } as unknown as Resultat)
  assert.equal(passages.length, 2)
  assert.match(passages[1]!.texte, /rien trouvé/)
})
test('un grand nombre se dit en millions', () => {
  assert.equal(simple(dire(23_440_000, 'fcfa')), '23,4 millions de FCFA')
  assert.equal(simple(dire(1_000_000, null)), '1 million')
  assert.equal(simple(dire(2500, 'fcfa')), '2 500 FCFA')
})

test('la lecture des lignes nomme les extrêmes et les pertes', () => {
  assert.equal(quantile([1, 2, 3, 4], 0.5), 2.5)
  const valeurs = [...Array(6).fill(-10), ...Array(6).fill(40), null], cles = [...Array(6).fill(0), ...Array(7).fill(1)]
  const amas = grouper(valeurs, cles, valeurs.map(() => true), i => ['Savon', 'Riz'][i]!)
  assert.equal(simple(lireGroupes(amas, FCFA)), 'Le groupe le plus haut est « Riz » (milieu à 40 FCFA), le plus bas est « Savon » (milieu à −10 FCFA), dont toutes les lignes sont sous zéro.')
  assert.match(lireGroupes([], FCFA), /Trop peu/)
  assert.match(simple(lireRepartition([1, 2, 3, 4, 5], FCFA)), /entre 2 FCFA et 4 FCFA/)
  assert.match(situer(100, Array.from({ length: 100 }, (_, i) => i), FCFA), /parmi les plus élevées/)
  assert.deepEqual([0.8, -0.5, 0.3, 0.1].map(force), ['fort', 'moyen', 'faible', 'très faible'])
  assert.match(simple(lireLien(-0.5, { label: 'Prix', unit: null }, FCFA)), /« Marge » a tendance à baisser\. Le lien est moyen\./)
})

test('chaque sorte de correction de la démo a son explication', () => {
  const { corrections } = lire<{ corrections: Correction[] }>('corrections')
  assert.deepEqual(corrections.filter(c => !estMot(c.kind)).map(c => c.kind), [])
  assert.deepEqual(resultat.corrections.journal.map(j => j.id.split('-')[0]!).filter(k => !estMot(k)), [])
})

const CSV = 'Date;Produit;Ville;Montant (FCFA);Marge;Nom client;N° commande\n' + Array.from({ length: 12 }, (_, i) => `0${i % 9 + 1}/01/2025;${['Riz', 'Savon'][i % 2]};${['Abidjan', 'Bouaké', 'Man'][i % 3]};${1000 + i} FCFA;${i * 10};Awa ${i};${i}\n`).join('')
test('les questions proposées citent les colonnes du fichier, jamais une colonne personnelle', async () => {
  const vue = observer(lireCsv(CSV))
  assert.deepEqual(vue, { nombres: ['Marge', 'Montant (FCFA)'], categories: ['Produit', 'Ville'], date: true })
  const questions = await questionsPour(new File([CSV], 'ventes.csv'))
  assert.equal(questions.length, 4)
  assert.equal(questions[0], 'Quelles valeurs de « Produit » font baisser « Marge » ?')
  assert.ok(!questions.join(' ').includes('Nom client'))
})
test('un fichier illisible ne propose rien et ne casse rien', async () => {
  assert.deepEqual(await questionsPour(new File(['x'], 'x.xlsx')), [])
  assert.deepEqual(await questionsPour(new File([''], 'x.csv')), [])
  assert.deepEqual(await lireXlsx(new Blob(['pas une archive'])), [])
  assert.deepEqual(proposer({ nombres: [], categories: [], date: false }), [])
  assert.deepEqual(lireCsv('a,"b ""c"", d"\n1,2\n'), [['a', 'b "c", d'], ['1', '2']])
})
