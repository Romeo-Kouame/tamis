import assert from 'node:assert/strict'
import { test } from 'node:test'
import { type Affiche, couper, dessinerAffiche, garder, HAUTEUR, LARGEUR, MAX_BARRES } from '../app/utils/affiche.ts'
import { modeleDePage, navigateur, utile } from '../app/utils/panne.ts'

const base = { ecrire: (v: number) => String(v), source: 'ventes.csv' }

/** Une toile qui retient ce qu'on lui fait dessiner. */
function toile() {
  const textes: { t: string, x: number, y: number, l: number, sens: string }[] = [], formes: number[][] = []
  const x = {
    font: '', textAlign: 'left', measureText: (t: string) => ({ width: t.length * 13 }),
    fillText(t: string, px: number, py: number) { textes.push({ t, x: px, y: py, l: t.length * 13, sens: x.textAlign }) },
    fillRect: (...r: number[]) => formes.push(r), roundRect: (...r: number[]) => formes.push(r.slice(0, 4)),
    arc: (px: number, py: number, r: number) => formes.push([px - r, py - r, 2 * r, 2 * r]),
    beginPath() {}, fill() {}, stroke() {}, moveTo() {}, lineTo() {},
  }
  return { x: x as unknown as CanvasRenderingContext2D, textes, formes }
}

const FIGURES: Record<string, Affiche> = {
  barres: { ...base, forme: 'barres', noms: ['Un nom de produit vraiment très long pour une seule barre', 'B', 'C'], valeurs: [1200, -300, null] },
  negatives: { ...base, forme: 'barres', noms: ['A', 'B'], valeurs: [-5, -80] },
  nulles: { ...base, forme: 'barres', noms: ['A', 'B'], valeurs: [0, 0] },
  courbe: { ...base, forme: 'courbe', noms: Array.from({ length: 60 }, (_, i) => `sem. ${i}`), valeurs: Array.from({ length: 60 }, (_, i) => i % 9 ? i * 3 : null) },
  parts: { ...base, forme: 'parts', noms: ['Un nom de produit vraiment très long', 'B', '3 autres'], valeurs: [1200, 300, 80] },
  empilees: { ...base, forme: 'colonnes', noms: Array.from({ length: 36 }, (_, i) => `mois ${i}`), valeurs: [], empile: true, series: [0, 1, 2, 3, 4, -1].map(t => ({ nom: `Une série au nom bien long ${t}`, teinte: t, valeurs: Array.from({ length: 36 }, (_, i) => i % 5 ? i * 9 : 0) })) },
  cotes: { ...base, forme: 'barres', noms: Array.from({ length: 20 }, (_, i) => `Une ville au nom très très long ${i}`), valeurs: [], series: [0, 1].map(t => ({ nom: `S${t}`, teinte: t, valeurs: Array.from({ length: 20 }, (_, i) => (i - 6) * 100) })) },
  suivies: { ...base, forme: 'courbe', noms: Array.from({ length: 12 }, (_, i) => `m${i}`), valeurs: [], series: [0, 1].map(t => ({ nom: `S${t}`, teinte: t, valeurs: Array.from({ length: 12 }, (_, i) => i % 4 ? i - 5 : null) })) },
  colonnes: { ...base, forme: 'colonnes', noms: Array.from({ length: 20 }, (_, i) => String(i * 1000)), valeurs: Array.from({ length: 20 }, (_, i) => i) },
}
for (const [nom, a] of Object.entries(FIGURES)) {
  test(`l'image « ${nom} » tient dans son cadre`, () => {
    const { x, textes, formes } = toile()
    dessinerAffiche(x, 'Un titre bien trop long '.repeat(9), 'Total, en FCFA', a)
    for (const { t, x: px, y, l, sens } of textes) {
      const debut = sens === 'right' ? px - l : sens === 'center' ? px - l / 2 : px
      assert.ok(debut >= 0 && debut + l <= LARGEUR && y > 0 && y < HAUTEUR, `${t} sort du cadre`)
    }
    for (const [px, py, l, h] of formes) assert.ok(px! >= 0 && py! >= 0 && px! + l! <= LARGEUR + 1 && py! + h! <= HAUTEUR + 1, `${px} ${py} ${l} ${h}`)
    assert.ok(textes.some(e => e.t === 'ventes.csv'))
  })
}

test('trop de barres : les plus grandes, celles du filtre, et la légende le dit', () => {
  const noms = Array.from({ length: 30 }, (_, i) => `n${i}`)
  const a: Affiche = { ...base, forme: 'barres', noms, valeurs: noms.map((_, i) => i + 1), vises: [0] }
  const gardees = garder(a)
  assert.equal(gardees.length, MAX_BARRES)
  assert.deepEqual([gardees[0]!.nom, gardees.at(-1)!.nom], ['n29', 'n0'])
  const { x, textes } = toile()
  dessinerAffiche(x, 'T', 'Total', a)
  assert.ok(textes.some(e => e.t === 'Total. Les 12 plus grandes valeurs sur 30.'))
})

test('un texte trop long est coupé', () => assert.equal(couper('Abidjan Plateau', 9, t => t.length), 'Abidjan…'))

test('une erreur utile est signalée, le bruit non', () => {
  assert.equal(utile(new TypeError('x is undefined')), 'TypeError: x is undefined')
  const extension = new Error('y')
  extension.stack = 'Error: y\n at chrome-extension://abc/x.js'
  for (const e of [null, 'texte', extension, new Error('ResizeObserver loop'), new TypeError('Failed to fetch'), Object.assign(new Error('Refus'), { status: 403 })])
    assert.equal(utile(e), '')
})

test('la page est donnée sans l\'identifiant de l\'analyse', () => {
  assert.equal(modeleDePage('/analyses/:id()'), '/analyses/[id]')
  assert.equal(modeleDePage('/:slug(.*)*'), '/[slug]')
  assert.equal(modeleDePage('/'), '/')
  assert.equal(modeleDePage(undefined), '/inconnue')
})

test('navigateur et système, rien d\'autre', () => {
  assert.equal(navigateur('Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36'), 'Chrome 143, Android')
  assert.equal(navigateur('Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1'), 'Safari 26, iPhone')
  assert.equal(navigateur('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0'), 'Edge 143, Windows')
  assert.equal(navigateur(''), 'Autre')
})
