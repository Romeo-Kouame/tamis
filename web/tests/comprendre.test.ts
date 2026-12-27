/* L'onglet « Comprendre » : chaque phrase dit ce que le calcul montre, et les lignes trouvées ici sont celles du serveur. */
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { type Geo, aplatir, reconnaitreLieux } from '../app/utils/carte.ts'
import { arretee, cascadePeriodes, cascadeTotal, deuxDernieres, direRupture, lireHeures, lireJours, lirePareto, niveler } from '../app/utils/comprendre.ts'
import { type Cube, type Dimension, EFFECTIF, type Mesure, type Part, regrouper, type Ruptures } from '../app/utils/cube.ts'
import { choixMarque, ecrireReglages, formesDe, lireReglages, tracer } from '../app/utils/libre.ts'
import { periodesCourtes } from '../app/utils/nombres.ts'
import { chercherLignes, debutPeriode, ecrireCase, finPeriode, lignesDecision, jourSemaine, type PageLignes, type QuestionLignes, questionDe, type TableLignes } from '../app/utils/lignes.ts'

const lire = <T>(f: string) => JSON.parse(readFileSync(new URL(f, import.meta.url), 'utf8')) as T
const cube = lire<Cube>('../app/data/cube.json'), geo = lire<Geo>('../app/data/cote-divoire.json')
const RIEN = { valeurs: {}, periode: null }
const montant = cube.measures.find(m => m.label === 'Montant')!, marge = cube.measures.find(m => m.label === 'Marge')!
const produit = cube.dimensions.find(d => d.label === 'Produit')!, ville = cube.dimensions.find(d => d.label === 'Ville')!
const plat = (t: string) => t.replaceAll('\u00a0', ' ')

/* --- Les lignes derrière un chiffre --- */
test('le navigateur trouve les mêmes lignes que le serveur', () => {
  const table = lire<TableLignes>('../public/demo/lignes.json')
  const essais = lire<{ asked: QuestionLignes, expected: PageLignes }[]>('./lignes.attendu.json')
  assert.ok(essais.length >= 30 && essais.some(e => e.expected.total > 8))
  for (const { asked, expected } of essais) {
    const p = chercherLignes(cube, table, { ...asked, limit: 8 })
    assert.deepEqual([p.total, p.filled], [expected.total, expected.filled], JSON.stringify(asked))
    if (expected.value === null || !expected.total) assert.ok(!p.value)
    else assert.ok(Math.abs(p.value! - expected.value) <= 1e-9 * Math.max(1, Math.abs(expected.value)), JSON.stringify(asked))
    assert.deepEqual(p.rows, expected.rows, JSON.stringify(asked))
  }
})
test('une sélection du tableau de bord redonne son propre total', () => {
  const table = lire<TableLignes>('../public/demo/lignes.json')
  const choix = { valeurs: { [ville.id]: [0, 2] }, periode: [2, 5] as [number, number] }
  const g = regrouper(cube, montant.id, null, choix).get(null)!, p = chercherLignes(cube, table, questionDe(cube, montant, choix))
  assert.deepEqual([p.total, Math.round(p.value!)], [g.lignes, Math.round(g.somme)])
})
test('les périodes commencent et finissent au bon jour', () => {
  assert.equal(jourSemaine('2025-01-01'), 2)
  assert.deepEqual(['year', 'month', 'week', 'day'].map(u => debutPeriode('2025-05-15', u)), ['2025-01-01', '2025-05-01', '2025-05-12', '2025-05-15'])
  assert.deepEqual([finPeriode('2024-02-01', 'month'), finPeriode('2025-12-01', 'month'), finPeriode('2025-05-12', 'week')], ['2024-02-29', '2025-12-31', '2025-05-18'])
})

/* --- 80/20 --- */
const part = (valeurs: number[], needed: number): Part => {
  const total = valeurs.reduce((a, b) => a + b, 0)
  return { id: 'd2', label: 'Produit', count: valeurs.length, wide: false, measures: [{ id: montant.id, total, count: valeurs.length, needed, reached: valeurs.slice(0, needed).reduce((a, b) => a + b, 0) / total, negative: 0, top: valeurs.map((v, i) => [`P${i}`, v]) }] }
}
test('le 80/20 nomme combien de valeurs portent le total', () => {
  const p = lirePareto(part([70, 15, 5, 4, 3, 3], 2), montant)!
  assert.equal(plat(p.phrase), '2 valeurs de « Produit » sur 6 font 85 % du total de « Montant ».')
  assert.deepEqual(p.barres.map(b => b.pese), [true, true, false, false, false, false])
  assert.ok(Math.abs(p.barres.at(-1)!.cumul - 1) < 1e-9)
  assert.match(plat(lirePareto(part([20, 20, 20, 20, 20], 4), montant)!.phrase), /^Rien ne domine : il faut 4 valeurs/)
  assert.match(plat(lirePareto(part([90, 5, 5], 1), montant)!.phrase), /^1 valeur de « Produit » sur 3 fait 90 %/)
  assert.equal(lirePareto(part([90, 5, 5], 1), EFFECTIF), null)
})
test('dans la démo, les parts sont celles du tableau de bord', () => {
  for (const s of cube.shares!.filter(x => cube.dimensions.some(d => d.id === x.id))) {
    const d = cube.dimensions.find(x => x.id === s.id)!
    for (const p of s.measures) {
      const g = regrouper(cube, p.id, d.id, RIEN)
      for (const [nom, v] of p.top) assert.ok(Math.abs(g.get(d.values.findIndex(x => x.label === nom))!.somme - v) < 1e-6)
    }
  }
})

/* --- Cascade --- */
test('la cascade va du départ à l\'arrivée sans rien perdre', () => {
  for (const d of cube.dimensions) {
    for (const [de, a] of [[0, 11], [10, 11], [6, 2]] as const) {
      const c = cascadePeriodes(cube, montant, d, RIEN, de, a)
      const vrai = (t: number) => regrouper(cube, montant.id, null, { valeurs: {}, periode: [t, t] }).get(null)!.somme
      assert.ok(Math.abs(c.depart - vrai(de)) < 1e-6 && Math.abs(c.arrivee - vrai(a)) < 1e-6)
      const pas = c.marches.slice(1, -1)
      assert.ok(Math.abs(c.depart + pas.reduce((s, x) => s + x.a - x.de, 0) - c.arrivee) < 1e-6)
      pas.forEach((x, i) => assert.ok(Math.abs(x.de - (i ? pas[i - 1]!.a : c.depart)) < 1e-6))
      assert.match(plat(c.phrase), c.arrivee > c.depart ? /augmente de/ : /baisse de/)
    }
  }
})
test('un produit vendu à perte se voit dans le total', () => {
  const c = cascadeTotal(cube, marge, produit, RIEN)
  assert.match(plat(c.phrase), /^« Savon parfumé » retire .+ au total de « Marge »\.$/)
  assert.ok(c.marches.at(-1)!.genre === 'borne' && c.marches.some(m => m.genre === 'moins'))
})
test('un dernier mois à peine commencé est laissé de côté', () => {
  assert.deepEqual(deuxDernieres(cube), [10, 11])
  const court = { ...cube, days: { ...cube.days!, n: cube.days!.n.slice(0, 365 - 25) } }
  assert.deepEqual(deuxDernieres(court), [9, 10])
  assert.equal(arretee(cube), null)
  assert.match(arretee(court)!, /^\d{4}-12-\d\d$/)
})

test('sur deux années, un mois dit la sienne', () => {
  assert.deepEqual(periodesCourtes(['2024-12-01', '2025-01-01'], 'month'), ['déc. 2024', 'janv. 2025'])
  assert.deepEqual(periodesCourtes(['2025-03-01', '2025-04-01'], 'month'), ['mars', 'avr.'])
  assert.deepEqual(periodesCourtes(['2024-12-30', '2025-01-06'], 'week'), ['30/12/24', '06/01/25'])
})

/* --- Ruptures, jours et heures --- */
test('une rupture dit quand, quoi et de combien', () => {
  const b: Ruptures = { unit: 'week', starts: ['2025-05-05', '2025-05-12'], tests: 3, main: { measure: montant, series: [] }, found: [] }
  const r = { measure: { ...montant, unit: 'fcfa' }, dimension: { id: 'd1', label: 'Ville' }, value: 'Bouaké', series: [], at: 1, before: 300_000, after: 100_000, percent: -66.7 }
  assert.equal(plat(direRupture(r, b).phrase), 'La semaine du 12/05/2025, « Montant » pour « Bouaké » passe de 300 000 FCFA à 100 000 FCFA par semaine (−67 %), et reste plus bas.')
})
const semaines = (valeurs: number[][]): Cube => ({ ...cube, measures: [montant], days: { label: 'Date', start: '2025-01-06', cut: false, n: valeurs.flat().map(() => 1), m: [{ sum: valeurs.flat(), count: valeurs.flat().map(() => 1) }] } })
test('un jour fort est nommé, un écart de hasard ne l\'est pas', () => {
  const fort = lireJours(semaines(Array.from({ length: 10 }, (_, s) => [100, 110, 95, 105, 100, 300, 90].map((v, i) => v + (s * 7 + i * 3) % 11))), montant)!
  assert.match(plat(fort.phrase), /^Le samedi est le jour le plus fort pour « Montant » : 30\d/)
  assert.match(plat(fort.detail), /^Le dimanche est le plus faible/)
  const plate = lireJours(semaines(Array.from({ length: 10 }, (_, s) => Array.from({ length: 7 }, (_, i) => 100 + (s * 31 + i * 17) % 40))), montant)!
  assert.equal(plate.phrase, 'Aucun jour de la semaine ne se détache vraiment.')
  assert.equal(lireJours({ ...cube, days: null }, montant), null)
})
test('le créneau le plus fort', () => {
  const h = lireHeures({ ...cube, measures: [montant], hours: [[0, 9, 4, 400, 4], [5, 18, 9, 2700, 9]] }, montant)!
  assert.match(plat(h.phrase), /le samedi entre 18 h et 19 h : 2 700/)
  assert.deepEqual(h.heures, [9, 18])
  assert.equal(lireHeures(cube, montant), null)
})

/* --- Carte --- */
const colonne = (noms: string[], others = 0): Dimension => ({ id: 'd1', label: 'Lieu', values: noms.map(label => ({ label })), empty: noms.length, others })
test('les villes se reconnaissent quelle que soit leur écriture', () => {
  assert.equal(aplatir('San-Pédro'), aplatir('SAN PEDRO'))
  const r = reconnaitreLieux(geo, ville)!
  assert.deepEqual([r.genre, r.pays.length, r.inconnus.length], ['villes', ville.values.length, 0])
  // Korhogo est au nord d'Abidjan, Bondoukou à l'est de Man.
  const de = (n: string) => geo.villes.find(v => v[0] === n)!
  assert.ok(de('Korhogo')[2] < de('Abidjan')[2] && de('Bondoukou')[1] > de('Man')[1])
})
test('communes, régions et districts ont chacun leur carte', () => {
  const c = reconnaitreLieux(geo, colonne(['Cocody', 'yopougon', 'Bouaké', 'Paris', 'Autres (3)'], 3))!
  assert.deepEqual([c.genre, c.communes.length, c.pays.length, c.inconnus], ['villes', 2, 1, [3, 4]])
  assert.equal(reconnaitreLieux(geo, colonne(['Poro', 'Gbêkê', 'Région du Tonkpi']))!.genre, 'regions')
  assert.equal(reconnaitreLieux(geo, colonne(['Savanes', 'Lagunes', 'Zanzan']))!.genre, 'districts')
  assert.equal(reconnaitreLieux(geo, colonne(['Riz', 'Café', 'Man'])), null)
  assert.equal(new Set(geo.regions.map(r => r.district)).size, 14)
})

/* --- Mon graphique --- */
test('un réglage impossible reprend une valeur qui existe', () => {
  const r = lireReglages(cube, 'zz~t~t~parts')
  assert.deepEqual([r.axe, r.serie, r.forme], ['t', '', 'barres'])
  assert.deepEqual(lireReglages(cube, ecrireReglages(r)), r)
  assert.deepEqual(formesDe(cube, { mesure: montant.id, axe: produit.id, serie: '' }), ['barres', 'parts'])
  assert.deepEqual(formesDe(cube, { mesure: cube.measures.find(m => m.role === 'mean')!.id, axe: produit.id, serie: '' }), ['barres'])
})
test('découper une mesure garde le même total', () => {
  const m: Mesure = montant, t = tracer(cube, { mesure: m.id, axe: 't', serie: produit.id, forme: 'barres' }, RIEN)
  assert.ok(t.series.length <= 6)
  const total = t.series.flatMap(s => s.valeurs).reduce((a: number, b) => a + (b ?? 0), 0)
  const vrai = regrouper(cube, m.id, 't', RIEN)
  assert.ok(Math.abs(total - [...vrai].reduce((s, [p, g]) => s + (p === null ? 0 : g.somme), 0)) < 1e-6)
  const parts = tracer(cube, { mesure: marge.id, axe: produit.id, serie: '', forme: 'parts' }, RIEN)
  assert.ok(parts.series[0]!.valeurs.every(v => v! > 0) && !parts.noms.includes('Savon parfumé'))
})
test('une barre du créateur mène à ses propres lignes', () => {
  const table = lire<TableLignes>('../public/demo/lignes.json')
  for (const r of [{ axe: 't', serie: ville.id, forme: 'barres' }, { axe: ville.id, serie: produit.id, forme: 'barres' }, { axe: produit.id, serie: '', forme: 'parts' }] as const) {
    const sel = { valeurs: { [cube.dimensions[2]!.id]: [0] }, periode: r.axe === 't' ? null : [1, 6] as [number, number] }, t = tracer(cube, { mesure: montant.id, ...r }, sel)
    t.series.forEach((s, i) => s.valeurs.forEach((v, k) => {
      const p = chercherLignes(cube, table, questionDe(cube, montant, choixMarque(t, k, i, sel)))
      assert.ok(Math.abs((p.value ?? 0) - (v ?? 0)) < 1e-6, `${t.noms[k]} ${s.nom}`)
    }))
  }
})
test('un filtre ne repeint pas les séries', () => {
  const t = tracer(cube, { mesure: montant.id, axe: 't', serie: produit.id, forme: 'courbe' }, { valeurs: { [produit.id]: [3] }, periode: null })
  assert.deepEqual(t.series.map(s => s.teinte), [3])
})
test('une décision ouvre ses lignes, sauf si elle vise tout le fichier', () => {
  const filter = { measure: marge.id, dimension: produit.id, value: 'Savon parfumé', period: null }
  const d = lignesDecision(cube, { title: 'Savon', filter })!, table = lire<TableLignes>('../public/demo/lignes.json')
  assert.ok(chercherLignes(cube, table, d.volets[0]!.question).value! < 0)
  assert.equal(lignesDecision(cube, { title: 'T', filter: { ...filter, dimension: null, value: null } }), null)
  assert.equal(lignesDecision({ ...cube, rows: undefined }, { title: 'T', filter }), null)
})
test('une case s\'écrit comme dans le fichier', () => {
  assert.deepEqual([null, true, 1234.5, '2025-03-04', '2025-03-04T14:30:00', '2025-03-04T00:00:00', 'Riz'].map(ecrireCase).map(t => t.replace(/\s/g, ' ')), ['vide', 'Oui', '1 234,5', '04/03/2025', '04/03/2025 14:30', '04/03/2025', 'Riz'])
})
test('les teintes se partagent les jours', () => {
  const n = niveler([0, null, ...Array.from({ length: 50 }, (_, i) => i + 1), 1_000_000])
  assert.deepEqual([null, 0, 1, 15, 25, 35, 1_000_000].map(n), [0, 0, 1, 2, 3, 4, 5])
  assert.equal(niveler([7, 7, 7])(7), 1)
})
