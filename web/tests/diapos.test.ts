import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import type { Cube } from '../app/utils/cube.ts'
import { disposer, type Figure, figureDe, GRAINS, mettreAEchelle, reduire } from '../app/utils/diapos.ts'
import type { Resultat } from '../app/utils/types.ts'

const lire = (nom: string) => JSON.parse(readFileSync(new URL(`../app/data/${nom}.json`, import.meta.url), 'utf8'))
const cube = lire('cube') as Cube, res = lire('result') as Resultat
const figures = res.decisions.map(d => figureDe(cube, res, d))
const ZONES = [{ x: 700, y: 60, l: 900, h: 620 }, { x: 20, y: 330, l: 320, h: 180 }]

test('chaque décision de la démo a son graphique', () => {
  assert.deepEqual(figures.map(f => f?.sorte), ['colonnes', 'colonnes', 'colonnes', 'nuage', 'nuage', 'colonnes', 'colonnes'])
})

test('le graphique montre les chiffres de la décision', () => {
  const colonnes = figures.map(f => f?.sorte === 'colonnes' ? f.colonnes : [])
  assert.equal(colonnes[0]!.find(c => c.vise)!.texte, '−4\u00a0764')
  assert.equal(colonnes[2]!.find(c => c.vise)!.texte, '39,4\u00a0%')
  // Quantité n'est pas dans le tableau de bord : les deux moyennes viennent du constat.
  assert.deepEqual(colonnes[5]!.map(c => c.texte), ['4,29', '9,02'])
  assert.equal(colonnes[1]!.reduce((s, c) => s + c.v, 0), res.rows)
})

test('le même nombre de grains partout, aucun hors du cadre', () => {
  for (const zone of ZONES) {
    for (const f of [...figures, { sorte: 'pluie' }, { sorte: 'sol' }, null] as (Figure | null)[]) {
      const g = disposer(f, zone, { l: 1600, h: 900 })
      assert.equal(g.length, GRAINS)
      assert.equal(new Set(g.map(x => x.cle)).size, GRAINS)
      if (f?.sorte !== 'colonnes' && f?.sorte !== 'nuage') continue
      for (const x of g.filter(x => x.opacite)) {
        assert.ok(x.x >= zone.x - 1 && x.x + x.l <= zone.x + zone.l + 1, 'largeur')
        assert.ok(x.y >= zone.y - x.h * 1.2 && x.y + x.h <= zone.y + zone.h + x.h * 1.2, 'hauteur')
      }
    }
  }
})

test('la hauteur d\'une colonne suit sa valeur', () => {
  const colonnes = [10, 5, -5].map((v, i) => ({ nom: `${i}`, v, texte: '', vise: false })), zone = ZONES[0]!
  const { zero, parUnite } = mettreAEchelle(colonnes, zone.h)
  const g = disposer({ sorte: 'colonnes', legende: '', colonnes }, zone, { l: 1600, h: 900 }).filter(x => x.opacite)
  colonnes.forEach((c, k) => {
    const siens = g.filter(x => Math.floor((x.x + x.l / 2 - zone.x) / (zone.l / 3)) === k), bouts = siens.flatMap(x => [x.y, x.y + x.h])
    const mesure = c.v > 0 ? zone.y + zero - Math.min(...bouts) : Math.max(...bouts) - zone.y - zero
    assert.ok(Math.abs(mesure - Math.abs(c.v) * parUnite) <= siens[0]!.h * 1.2, `${c.v} : ${mesure}`)
  })
})

test('sur un petit écran, la valeur visée reste', () => {
  const colonnes = [9, 8, 7, 1, 6].map((v, i) => ({ nom: `${i}`, v, texte: '', vise: v === 1 }))
  assert.deepEqual(reduire(colonnes, 3).map(c => c.v), [9, 8, 1])
  assert.equal(reduire(colonnes, 5), colonnes)
})
