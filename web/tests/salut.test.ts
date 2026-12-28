import assert from 'node:assert/strict'
import { test } from 'node:test'
import { saluer } from '../app/utils/salut.ts'

test('la salutation suit l\'heure', () => {
  const a = (h: number, m = 0) => Object.values(saluer(new Date(2026, 11, 28, h, m))).join(', ')
  assert.deepEqual([a(0), a(4, 59), a(5), a(11, 59), a(12), a(17, 59), a(18), a(23, 59)], [
    'Bonsoir, cette nuit', 'Bonsoir, cette nuit', 'Bonjour, ce matin', 'Bonjour, ce matin',
    'Bon après-midi, cet après-midi', 'Bon après-midi, cet après-midi', 'Bonsoir, ce soir', 'Bonsoir, ce soir',
  ])
})
