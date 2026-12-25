/* La scène ne montre que de vraies lignes : ses effectifs doivent être ceux du moteur. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { type Cube, regrouper } from '../app/utils/cube.ts'
import { avancer, grainsDe, RAYON_TAMIS, ranger, SOL, verser } from '../app/utils/grains.ts'

const cube = JSON.parse(readFileSync(new URL('../app/data/cube.json', import.meta.url), 'utf8')) as Cube
const grains = grainsDe(cube)
const rangement = ranger(grains, 6, 12, 2, 13)

test('un grain par ligne gardée', () => {
  assert.equal(grains.length, 1221)
  const parProduit = regrouper(cube, 'rows', 'd2', { valeurs: {}, periode: null })
  for (const g of rangement.parProduit) assert.equal(g.lignes, parProduit.get(g.produit)!.lignes)
  assert.equal(rangement.parMois.reduce((s, g) => s + g.lignes, 0), 1221)
})

test('le tas tient dans le tamis et les doublons restent sur la maille', () => {
  const { tas, chute } = verser(1221, 13)
  assert.equal(tas.length, 1234 * 4)
  for (let i = 0; i < 1234; i++) {
    assert.ok(Math.hypot(tas[i * 4]!, tas[i * 4 + 2]!) < RAYON_TAMIS)
    assert.equal(chute[i * 4 + 1]! > 0, i >= 1221)
  }
})

test('aucun grain sous le sol, aucun grain superposé', () => {
  for (const place of [rangement.produits, rangement.mois]) {
    const vus = new Set<string>()
    for (let i = 0; i < 1221; i++) {
      assert.ok(place[i * 4 + 1]! > SOL)
      vus.add([0, 1, 2].map(k => place[i * 4 + k]!.toFixed(2)).join())
    }
    assert.equal(vus.size, 1221)
  }
})

test('la scène se pose sur chaque texte', () => {
  assert.deepEqual([0, 1 / 3, 2 / 3, 1, -1, 2].map(p => Math.round(avancer(p, 4) * 1000) / 1000), [0, 1, 2, 3, 0, 3])
})
