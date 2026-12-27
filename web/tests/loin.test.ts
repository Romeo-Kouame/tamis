/* « Aller plus loin » : prévisions racontées, objectifs, formules, réunion de fichiers et adresse d'une base. */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { compteLecture, lireAdresseBase } from '../app/utils/basePostgres.ts'
import type { Cube, MesurePrevue, Previsions } from '../app/utils/cube.ts'
import { ajouterFichiers, MAX_FICHIERS, MAX_OCTETS } from '../app/utils/envoi.ts'
import { proposerFormules } from '../app/utils/formules.ts'
import { ajouterJours } from '../app/utils/lignes.ts'
import { lireChiffre, type Objectif, parPeriode, rythmeActuel, suivreObjectif } from '../app/utils/objectifs.ts'
import { direAssemblage } from '../app/utils/reunir.ts'
import { arrondir, direPrevision, mesurePrevue } from '../app/utils/previsions.ts'

const plat = (t: string) => t.replaceAll('\u00a0', ' ')
const MONTANT = { id: 'm2', label: 'Montant', role: 'sum' as const, unit: 'fcfa', value: null }
const RETARD = { id: 'm3', label: 'Statut', role: 'rate' as const, unit: null, value: 'En retard' }

/** Un an et demi de ventes : 100 par jour en 2025, 200 en 2026, une ligne sur quatre en retard. */
function cube(jours: number, debut = '2025-01-01'): Cube {
  const v = Array.from({ length: jours }, (_, i) => ajouterJours(debut, i) < '2026' ? 100 : 200), n = v.map(() => 4)
  return {
    period: 'month', time_label: 'Date', periods: [], dimensions: [], measures: [MONTANT, RETARD],
    cells: { t: [0], d: [], n: [jours * 4], m: [{ sum: [v.reduce((a, b) => a + b, 0)], count: [jours * 4] }, { sum: [jours], count: [jours * 4] }] },
    days: { label: 'Date', start: debut, cut: false, n, m: [{ sum: v, count: n }, { sum: v.map(() => 1), count: n }] },
  }
}
const viser = (o: Partial<Objectif>): Objectif => ({ id: '1', measure: 'Montant', value: null, per: 'month', direction: 1, target: 3000, ...o })

/* --- Objectifs --- */
test('un mois commencé ne se juge pas', () => {
  const s = suivreObjectif(cube(45), viser({}))!
  assert.deepEqual([s.atteint, plat(s.valeur), s.periodes.length], [true, '3 100 FCFA', 1])
  assert.match(plat(s.detail), /^Janvier 2025 : 100 FCFA de mieux que prévu\. Février 2025, pas encore fini : encore 1 600 FCFA à faire\.$/)
  assert.deepEqual(parPeriode(cube(45), MONTANT, 'month').map(p => p.entiere), [true, false])
})
test('un premier mois incomplet ne compte pas non plus', () => {
  assert.deepEqual(suivreObjectif(cube(60, '2025-01-20'), viser({}))!.periodes.map(p => p.debut), ['2025-02-01'])
  // Deux jours fermés au début d'un mois ne le rendent pas incomplet.
  assert.equal(parPeriode(cube(29, '2025-01-03'), MONTANT, 'month')[0]!.entiere, true)
})
test('au plus, en part, et sur tout le fichier', () => {
  const s = suivreObjectif(cube(59), viser({ measure: 'statut', value: 'en retard', direction: -1, target: 0.2 }))!
  assert.equal(s.atteint, false)
  assert.match(plat(s.titre), /^Part « En retard » : au plus 20 % par mois$/)
  assert.match(plat(s.detail), /5 points au-dessus de la limite.*Atteint 0 fois sur 2 mois/)
  const tout = suivreObjectif(cube(10), viser({ per: 'file', target: 2000 }))!
  assert.deepEqual([tout.atteint, tout.part, plat(tout.detail)], [false, 0.5, 'Il manque 1 000 FCFA.'])
})
test('un objectif impossible à mesurer le dit', () => {
  assert.equal(suivreObjectif(cube(40), viser({ measure: 'Marge' })), null)
  assert.match(suivreObjectif(cube(10), viser({}))!.detail, /pas encore un mois entier/)
  const s = suivreObjectif({ ...cube(10), days: null }, viser({}))!
  assert.deepEqual([s.atteint, s.part], [null, null])
  assert.match(s.detail, /pas de date/)
  // Viser zéro : aucune barre, mais un verdict.
  assert.deepEqual([suivreObjectif(cube(31), viser({ target: 0 }))!.part, suivreObjectif(cube(31), viser({ target: 0 }))!.atteint], [null, true])
})
test('la prévision dit si l\'objectif est à portée', () => {
  const avec = (points: [number, number, number][]): Cube => ({ ...cube(31), forecast: { unit: 'month', starts: ['2025-01-01'], ahead: ['2025-02-01'], started: false, needed: 12, periods: 12, measures: [{ ...MONTANT, series: [], method: 'level', tests: 6, points }] } })
  assert.match(suivreObjectif(avec([[3500, 3100, 3900]]), viser({}))!.detail, /Pour février 2025, l'objectif est probable/)
  assert.match(suivreObjectif(avec([[3000, 2500, 3500]]), viser({}))!.detail, /possible, sans être sûr/)
  assert.match(suivreObjectif(avec([[2000, 1500, 2500]]), viser({}))!.detail, /hors de portée/)
  assert.match(suivreObjectif(avec([[2000, 1500, 2500]]), viser({ direction: -1 }))!.detail, /probable/)
})
test('un chiffre visé se lit comme on l\'écrit', () => {
  assert.deepEqual(['5 000 000', '5\u202f000,5 FCFA', '12,5 %', '-3', 'beaucoup', '', '1e9', '1.000.000'].map(lireChiffre), [5e6, 5000.5, 12.5, -3, null, null, null, null])
  assert.deepEqual(rythmeActuel(cube(59), MONTANT, 'month'), { valeur: 2950, sur: 2 })
  assert.equal(rythmeActuel(cube(10), MONTANT, 'year'), null)
})

/* --- Prévisions --- */
const prevoir = (m: Partial<MesurePrevue>, p: Partial<Previsions> = {}) => {
  const mesure = { ...MONTANT, series: [1, 2], ...m }
  return direPrevision({ unit: 'month', starts: [], ahead: ['2026-01-01', '2026-02-01'], started: false, needed: 12, periods: 7, measures: [mesure], ...p }, mesure)
}
test('une prévision donne sa fourchette et d\'où elle vient', () => {
  const r = prevoir({ method: 'season', tests: 9, points: [[1_234_567, 1_100_000, 1_369_134], [900, 800, 1000]] })
  assert.match(plat(r.phrase), /^En janvier 2026, « Montant » devrait être autour de 1,2 million de FCFA, entre 1,1 million de FCFA et 1,4 million de FCFA\.$/)
  assert.match(plat(r.detail), /même mois de l'année d'avant.*Essayée 9 fois.*8 fois sur 10/)
  assert.deepEqual(r.points.map(p => p.quand), ['janvier 2026', 'février 2026'])
  assert.deepEqual([1234.5, 0.012345, -98765, 0].map(arrondir), [1230, 0.0123, -98800, 0])
})
test('sans prévision, la raison est dite', () => {
  assert.match(plat(prevoir({ reason: 'short' }).detail), /au moins 12 mois entiers.*en compte 7/)
  assert.match(plat(prevoir({ reason: 'short' }, { unit: 'week', needed: 16 }).detail), /16 semaines entières/)
  for (const reason of ['flat', 'erratic', 'gaps'] as const) assert.ok(prevoir({ reason }).phrase.includes('Montant') && !prevoir({ reason }).points.length)
  const p = { measures: [{ ...MONTANT, id: 'rows', series: [], points: [] }, { ...MONTANT, series: [], points: [] }] } as unknown as Previsions
  assert.deepEqual([mesurePrevue(p, 'rows').id, mesurePrevue(p, 'autre').id], ['rows', 'm2'])
})

/* --- Formules --- */
test('les formules proposées suivent les colonnes du fichier', () => {
  const colonnes = [['Date commande', 'date'], ['Date de livraison', 'date'], ['Montant', 'number'], ['Coût', 'number'], ['Quantité', 'number']].map(([name, type]) => ({ name: name!, type: type as 'date' }))
  assert.deepEqual(proposerFormules(colonnes).map(i => i.name), ['Marge', 'Taux de marge', 'Prix moyen', 'Délai en jours'])
  assert.equal(proposerFormules(colonnes).at(-1)!.formula, 'jours([Date de livraison]; [Date commande])')
  assert.ok(!proposerFormules([...colonnes, { name: 'MARGE', type: 'number' }]).some(i => i.name === 'Marge'))
  assert.deepEqual(proposerFormules([{ name: 'Ville', type: 'category' }]), [])
})

/* --- Plusieurs fichiers --- */
test('les fichiers s\'ajoutent sans doublon ni dépassement', () => {
  const f = (name: string, size = 10) => ({ name, size, lastModified: 1 }), a = f('a.csv')
  assert.deepEqual(ajouterFichiers([a], [f('b.csv'), f('a.csv')]).fichiers.map(x => x.name), ['a.csv', 'b.csv'])
  assert.match(ajouterFichiers([a], [f('b.pdf')]).refus, /« b\.pdf » : Format/)
  assert.deepEqual(ajouterFichiers([a], [f('b.pdf')]).fichiers, [a])
  assert.match(ajouterFichiers([a], [f('b.csv', MAX_OCTETS)]).refus, /en tout/)
  assert.match(ajouterFichiers([], Array.from({ length: MAX_FICHIERS + 1 }, (_, i) => f(`${i}.csv`))).refus, /12 fichiers/)
  assert.equal(ajouterFichiers([], [f('b.pdf')]).refus.startsWith('Format'), true)
})

test('le résultat dit de quels fichiers il vient', () => {
  assert.equal(direAssemblage(null), '')
  assert.equal(plat(direAssemblage({ mode: 'stack', files: ['a.csv', 'b.csv', 'c.csv'], origin: 'Fichier' })), '3 tableaux mis bout à bout.')
  assert.equal(plat(direAssemblage({ mode: 'join', files: ['ventes.csv', 'clients.csv'], rows: 900, matched: 862, unused: 3 })), '« ventes.csv » complété par « clients.csv » : 38 lignes sur 900 sans correspondance.')
  assert.match(direAssemblage({ mode: 'join', files: ['v', 'c'], rows: 9, matched: 9, unused: 0 }), /chaque ligne/)
})

/* --- Base PostgreSQL --- */
test('l\'adresse d\'une base remplit le formulaire', () => {
  assert.deepEqual(lireAdresseBase(' postgresql://awa:mot%40passe@db.exemple.com/ventes?sslmode=require '), { host: 'db.exemple.com', port: 5432, database: 'ventes', user: 'awa', password: 'mot@passe' })
  assert.deepEqual(lireAdresseBase('psql \'postgres://u:p@h.exemple.com:6543/b\'')!.port, 6543)
  for (const rate of ['', 'db.exemple.com', 'https://exemple.com', 'postgresql://', 'postgresql://u:%zz@h/b']) assert.equal(lireAdresseBase(rate), null, rate)
  assert.match(compteLecture('Ma Base'), /DATABASE "Ma Base"/)
  assert.match(compteLecture('a"; DROP'), /"a""; DROP"/)
})
