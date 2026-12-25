/* Croisement, comparaison et rangement des grains : les chiffres et les places doivent être justes. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { croiser, type Cube, EFFECTIF, periodeAvant, regrouper } from '../app/utils/cube.ts'
import { empilerGrains, essaimer } from '../app/utils/semis.ts'

const lire = (chemin: string) => JSON.parse(readFileSync(new URL(chemin, import.meta.url), 'utf8'))
const cube = lire('../app/data/cube.json') as Cube
const vide = { valeurs: {}, periode: null }

test('les cases d\'un croisement redonnent chaque total', () => {
  const [a, b] = cube.dimensions as [Cube['dimensions'][0], Cube['dimensions'][0]]
  for (const m of [EFFECTIF, ...cube.measures.filter(x => x.role === 'sum')]) {
    for (const autre of [b.id, 't']) {
      const table = croiser(cube, m, a.id, autre, vide), totaux = regrouper(cube, m.id, a.id, vide)
      assert.equal(table.size, totaux.size)
      for (const [i, ligne] of table) assert.ok(Math.abs([...ligne.values()].reduce((s, v) => s + v, 0) - totaux.get(i)!.somme) < 1e-6)
    }
  }
})

test('un croisement ignore les filtres posés sur ses axes, et suit les autres', () => {
  const [a, b, c] = cube.dimensions as Cube['dimensions']
  const libre = croiser(cube, EFFECTIF, a!.id, b!.id, vide)
  assert.deepEqual(croiser(cube, EFFECTIF, a!.id, b!.id, { valeurs: { [a!.id]: [0], [b!.id]: [1] }, periode: null }), libre)
  const filtre = croiser(cube, EFFECTIF, a!.id, b!.id, { valeurs: { [c!.id]: [1] }, periode: [0, 2] })
  const attendu = regrouper(cube, 'rows', null, { valeurs: { [c!.id]: [1] }, periode: [0, 2] }).get(null)!.lignes
  assert.equal([...filtre.values()].flatMap(l => [...l.values()]).reduce((s, v) => s + v, 0), attendu)
})

test('la période précédente a la même durée, ou n\'existe pas', () => {
  assert.deepEqual(periodeAvant([6, 11]), [0, 5])
  assert.deepEqual(periodeAvant([4, 4]), [3, 3])
  assert.equal(periodeAvant([2, 6]), null)
  assert.equal(periodeAvant(null), null)
})

test('aucun grain ne sort du cadre, aucune case vide n\'est placée', () => {
  const { measures, v, d } = lire('../app/data/result.json').dashboard.sample as { measures: object[], v: (number | null)[][], d: number[][] }
  measures.forEach((_, k) => {
    const valeurs = v[k]!, connues = valeurs.filter(x => x !== null), e = { bas: Math.min(...connues), haut: Math.max(...connues) }
    const ordre = [...new Set(d[0])].sort((x, y) => x - y)
    for (const places of [empilerGrains(valeurs, e, 300, 280, 6), essaimer(valeurs, d[0]!, ordre, e, 300, 280, 6)]) {
      places.forEach((p, i) => {
        assert.equal(p === null, valeurs[i] === null)
        if (p) assert.ok(p.x >= 0 && p.x <= 300 && p.y >= 0 && p.y <= 280, JSON.stringify(p))
      })
    }
  })
})

test('la carte du nettoyage et le flux racontent la même histoire', () => {
  const { cleaning: { flow, map }, rows } = lire('../app/data/result.json')
  const somme = (t: number[]) => t.reduce((s, x) => s + x, 0)
  assert.equal(flow.received, somme(map.lines))
  assert.equal(somme(map.removed), flow.received - rows)
  assert.equal(somme(flow.kept.map((k: { count: number }) => k.count)), rows)
})
