import assert from 'node:assert/strict'
import { test } from 'node:test'
import { lireEtapes } from '../app/utils/flux.ts'

test('les étapes se lisent même coupées au milieu d\'une lettre accentuée', async () => {
  const envoi = new TextEncoder().encode('data: {"text":"vérifié"}\n\ndata: {"fin":1}\n\n')
  for (const taille of [1, 7, 1000]) {
    const lues: unknown[] = []
    await lireEtapes(new ReadableStream({
      start(c) {
        for (let i = 0; i < envoi.length; i += taille) c.enqueue(envoi.slice(i, i + taille))
        c.close()
      },
    }), e => lues.push(e))
    assert.deepEqual(lues, [{ text: 'vérifié' }, { fin: 1 }])
  }
})
