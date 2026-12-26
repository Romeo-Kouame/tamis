import assert from 'node:assert/strict'
import { test } from 'node:test'
import { adresseInterne } from '../shared/utils/adresse.ts'
import { lireJeton } from '../shared/utils/jeton.ts'

const attendu = { id: 'tamis', nonce: 'abc' }, maintenant = 1_800_000_000_000
const bon = { iss: 'https://accounts.google.com', aud: 'tamis', exp: 1_800_000_100, nonce: 'abc', email: 'Awa.Koné@gmail.com', email_verified: true }
const jeton = (dit: object) => `e30.${Buffer.from(JSON.stringify(dit)).toString('base64url')}.signature`
const lire = (dit: object) => lireJeton(jeton({ ...bon, ...dit }), attendu, maintenant)

test('une adresse gérée par Google est reconnue', () => {
  assert.deepEqual(lire({}), { email: 'awa.koné@gmail.com', sure: true })
  assert.deepEqual(lire({ email: 'awa@ecole.ci', hd: 'ecole.ci' }), { email: 'awa@ecole.ci', sure: true })
  // Vérifiée un jour, mais tenue par une autre messagerie : un code sera demandé.
  assert.equal(lire({ email: 'awa@yahoo.fr' })?.sure, false)
  assert.equal(lire({ email: 'awa@gmail.com.pirate.co' })?.sure, false)
})
test('un jeton destiné à un autre, périmé, rejoué ou sans adresse vérifiée est refusé', () => {
  for (const faux of [{ iss: 'https://pirate.co' }, { aud: 'autre' }, { exp: 1_799_999_999 }, { exp: '9' }, { nonce: 'xyz' }, { nonce: undefined }, { email_verified: false }, { email_verified: 'true' }, { email: undefined }])
    assert.equal(lire(faux), null, JSON.stringify(faux))
  for (const faux of [undefined, '', 'abc', 'a.b.c', 5]) assert.equal(lireJeton(faux, attendu, maintenant), null)
  assert.equal(lireJeton(jeton({ ...bon, nonce: '' }), { id: 'tamis', nonce: '' }, maintenant), null)
})
test('on ne revient que sur ce site', () => {
  assert.equal(adresseInterne('/compte?a=1'), '/compte?a=1')
  for (const v of ['//pirate.co', '/\\pirate.co', 'https://pirate.co', '/\tx', undefined, 3]) assert.equal(adresseInterne(v), '/analyses')
})
