import assert from 'node:assert/strict'
import { test } from 'node:test'
import { direSemaine, parSemaine } from '../app/utils/semaine.ts'

/* Quatre semaines qui finissent un dimanche : 2026-11-30 est un lundi. */
const jours = (n: number, valeur: (i: number) => number) => Array.from({ length: n }, (_, i) => ({ day: new Date(Date.UTC(2026, 10, 30 + i)).toISOString().slice(0, 10), visits: valeur(i) }))

test('chaque jour de la semaine a sa moyenne, et le meilleur est nommé', () => {
  const l = jours(28, i => i % 7 === 1 ? 12 : 3), barres = parSemaine(l, '2026-01-01')
  assert.deepEqual(barres.map(b => b.moyenne), [3, 12, 3, 3, 3, 3, 3])
  assert.match(direSemaine(barres, 4).phrase, /^Le mardi est votre meilleur jour/)
})

test('les jours non comptés et la journée en cours ne tirent pas la moyenne vers le bas', () => {
  const l = jours(28, i => i < 14 ? 0 : i === 27 ? 0 : 10)
  assert.deepEqual(parSemaine(l, l[14]!.day).map(b => b.moyenne), [10, 10, 10, 10, 10, 10, 10])
  // Le site n'existait pas encore un dimanche : pas de valeur, plutôt qu'un zéro.
  assert.equal(parSemaine(l.slice(0, 10), l[7]!.day)[6]!.moyenne, null)
})

test('rien n\'est affirmé sans visite, à égalité, ou sur une seule semaine', () => {
  const lire = (n: number, v: (i: number) => number) => direSemaine(parSemaine(jours(n, v), '2026-01-01'), n / 7)
  assert.deepEqual(lire(28, () => 0), { meilleur: null, phrase: 'Pas encore de visite sur cette période.' })
  assert.equal(lire(28, () => 4).phrase, 'Aucun jour ne se détache des autres.')
  assert.equal(lire(28, i => i % 7 === 3 ? 11 : 10).phrase, 'Les jours se ressemblent\u00a0: le jeudi devance à peine les autres.')
  assert.match(lire(7, i => i).phrase, /^Le dimanche arrive en tête, sur une seule semaine/)
})
