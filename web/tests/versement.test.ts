import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import type { Cube } from '../app/utils/cube.ts'
import { empiler, lignesDe } from '../app/utils/versement.ts'

const cube = JSON.parse(readFileSync(new URL('../app/data/cube.json', import.meta.url), 'utf8')) as Cube
const total = cube.cells.n.reduce((a, b) => a + b, 0)
const compter = (place: Uint16Array, c: number) => place.filter(x => x === c).length

test('un grain par ligne, et chaque colonne porte son vrai effectif', () => {
  const l = lignesDe(cube)
  assert.equal(l.total, total)
  assert.equal(l.montrees, total)
  assert.deepEqual(l.rangs.map(r => r.nom), ['Produit', 'Ville', 'Livraison', 'Mois'])
  for (const r of l.rangs) r.colonnes.forEach((c, i) => assert.equal(compter(r.place, i), c.lignes, `${r.nom} ${c.nom}`))
})

test('un gros fichier est montré par un échantillon régulier, sans changer les effectifs écrits', () => {
  const l = lignesDe(cube, 300)
  assert.equal(l.montrees, 300)
  const r = l.rangs[0]!
  assert.equal(r.colonnes.reduce((a, c) => a + c.lignes, 0), total)
  r.colonnes.forEach((c, i) => assert.ok(Math.abs(compter(r.place, i) / 300 - c.lignes / total) < 0.05))
})

test('les valeurs absentes ont leur colonne', () => {
  const vide = structuredClone(cube)
  vide.cells.d[0]![0] = vide.dimensions[0]!.empty
  vide.cells.t[0] = null
  const l = lignesDe(vide)
  assert.equal(l.rangs[0]!.colonnes.at(-1)!.nom, 'vide')
  assert.equal(l.rangs.at(-1)!.colonnes.at(-1)!.lignes, vide.cells.n[0])
})

test('sans catégorie ni date, il reste une colonne', () => {
  const l = lignesDe({ ...cube, periods: [], dimensions: [], cells: { ...cube.cells, d: [] } })
  assert.deepEqual(l.rangs.map(r => r.colonnes), [[{ nom: 'Toutes les lignes', court: 'Toutes', lignes: total }]])
})

test('les grains restent dans la zone, sans se chevaucher, les lignes visées en bas', () => {
  const l = lignesDe(cube)
  for (const zone of [{ x: 0, y: 150, l: 800, h: 380 }, { x: 0, y: 116, l: 340, h: 200 }]) {
    for (const r of l.rangs) {
      const vise = Uint8Array.from(l.rangs[0]!.place, c => c === 2 ? 1 : 0)
      const { but, rayon } = empiler(r, vise, zone)
      const vus = new Set<string>()
      let basVise = Infinity, hautAutre = -Infinity
      for (let i = 0; i < vise.length; i++) {
        const x = but[i * 2]!, y = but[i * 2 + 1]!
        assert.ok(x > zone.x - 1 && x < zone.x + zone.l + 1 && y >= zone.y - 0.01 && y <= zone.y + zone.h, `${r.nom} ${x} ${y}`)
        vus.add(`${x.toFixed(2)} ${y.toFixed(2)}`)
        if (r.place[i] !== 0) continue
        if (vise[i]) basVise = Math.min(basVise, y)
        else hautAutre = Math.max(hautAutre, y)
      }
      assert.equal(vus.size, vise.length)
      assert.ok(rayon > 0.4)
      if (basVise < Infinity && hautAutre > -Infinity) assert.ok(basVise >= hautAutre - 0.01)
    }
  }
})
