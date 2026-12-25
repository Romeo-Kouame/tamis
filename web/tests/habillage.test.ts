import assert from 'node:assert/strict'
import { test } from 'node:test'
import { type Forme, FORMES, remplir } from '../app/utils/formes.ts'
import { adresseMesuree } from '../app/utils/mesure.ts'

test('la mesure des visites ignore les pages privées, les filtres et les liens partagés', () => {
  const site = 'https://tamis.exemple'
  assert.equal(adresseMesuree(`${site}/demo?vue=tableau&p=1.3`), `${site}/demo`)
  assert.equal(adresseMesuree(`${site}/`), `${site}/`)
  for (const prive of ['/analyses', '/analyses/123', '/cles', '/connexion?suite=/cles', '/partage/secret']) assert.equal(adresseMesuree(site + prive), null)
})

test('chaque sculpture tient dans le nombre de grains prévu, avec un accent', () => {
  for (const forme of Object.keys(FORMES) as Forme[]) {
    const { points } = remplir(forme, 1050), nombre = points.length / 4
    assert.ok(nombre > 400 && nombre <= 1050, `${forme} : ${nombre}`)
    assert.ok(points.every(Number.isFinite), forme)
    assert.ok(points.some((v, i) => i % 4 === 3 && v === 2), `${forme} : aucun accent`)
  }
})
