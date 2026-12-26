import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { ORIGINES, origineDe } from '../app/utils/origine.ts'

const ICI = 'https://tamis.exemple/demo'

test('le site précédent donne une famille, jamais une adresse', () => {
  for (const [venant, attendu] of [
    ['https://www.linkedin.com/', 'linkedin'], ['https://lnkd.in/abc', 'linkedin'], ['android-app://com.linkedin.android/', 'linkedin'],
    ['https://l.facebook.com/', 'facebook'], ['https://web.whatsapp.com/', 'whatsapp'], ['https://t.co/x', 'x'],
    ['https://www.google.com/', 'search'], ['https://www.google.co.uk/', 'search'], ['https://www.google.ci/', 'search'], ['https://mail.google.com/', 'email'],
    ['https://chatgpt.com/', 'ai'], ['https://github.com/', 'github'], ['https://blog.exemple.org/article', 'other'], ['https://fauxlinkedin.com/', 'other'],
    ['https://linkedin.com.piege.org/', 'other'], ['', 'direct'], ['pas une adresse', 'direct'], ['https://tamis.exemple/contact', 'direct'],
  ] as const) assert.equal(origineDe(ICI, venant), attendu, venant)
})

test('un lien marqué passe avant le site précédent, si la marque est connue', () => {
  assert.equal(origineDe(`${ICI}?de=whatsapp`, ''), 'whatsapp')
  assert.equal(origineDe(`${ICI}?de=cv`, 'https://www.linkedin.com/'), 'cv')
  assert.equal(origineDe(`${ICI}?de=toString`, 'https://www.linkedin.com/'), 'linkedin')
  assert.equal(origineDe(`${ICI}?de=n-importe-quoi`, ''), 'direct')
})

test('le site et l\'API ont la même liste', () => {
  const api = readFileSync(new URL('../../api/src/tamis_api/schemas.py', import.meta.url), 'utf8').match(/^Source = Literal\[([^\]]+)\]/m)![1]!
  assert.deepEqual([...api.matchAll(/"(\w+)"/g)].map(m => m[1]).sort(), Object.keys(ORIGINES).sort())
})
