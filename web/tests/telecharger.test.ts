import assert from 'node:assert/strict'
import { test } from 'node:test'
import { lireFichier } from '../app/utils/telecharger.ts'

const corps = (...tailles: number[]) => new ReadableStream({
  start(c) {
    for (const t of tailles) c.enqueue(new Uint8Array(t))
    c.close()
  },
})

test('la progression suit les octets reçus, jusqu\'au bout', async () => {
  const pas: [number, number][] = []
  const b = await lireFichier(new Response(corps(40, 60), { headers: { 'x-file-size': '100', 'content-type': 'application/pdf' } }), 0, (r, t) => pas.push([r, t]))
  assert.deepEqual(pas, [[0, 100], [40, 100], [100, 100]])
  assert.deepEqual([b.size, b.type], [100, 'application/pdf'])
})

test('un fichier coupé ou vide n\'est jamais enregistré', async () => {
  await assert.rejects(lireFichier(new Response(corps(40), { headers: { 'x-file-size': '100' } }), 0, () => {}), /coupé/)
  await assert.rejects(lireFichier(new Response(corps()), 0, () => {}), /coupé/)
})

test('la longueur d\'une réponse compressée ne sert pas de total', async () => {
  let total = -1
  await lireFichier(new Response(corps(100), { headers: { 'content-encoding': 'gzip', 'content-length': '30' } }), 0, (_, t) => total = t)
  assert.equal(total, 0)
})

test('le message du serveur est repris tel quel', async () => {
  const r = new Response(JSON.stringify({ error: { code: 'not_found', message: 'Ce fichier n\'existe plus.' } }), { status: 404 })
  await assert.rejects(lireFichier(r, 0, () => {}), /Ce fichier n'existe plus\./)
  await assert.rejects(lireFichier(new Response('<html>', { status: 502 }), 0, () => {}), /Réessayez/)
})
