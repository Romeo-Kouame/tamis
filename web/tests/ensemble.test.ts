import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { afterEach, test } from 'node:test'
import { direAvis } from '../app/utils/avis.ts'
import { couperEnLignes } from '../app/utils/imageResume.ts'
import { nombre, parler, periode } from '../app/utils/nombres.ts'
import { SCENES } from '../app/utils/video.ts'

const vide = { before: null, after: null, job_id: 'a1', due: null, detail: null }
afterEach(() => parler('fr'))

test('un avis dit ce qui se passe et où aller', () => {
  assert.equal(direAvis({ ...vide, kind: 'comment' }).vers, '/analyses/a1#commentaires')
  assert.match(direAvis({ ...vide, kind: 'schedule', detail: 'away' }).texte, /en pause/)
  assert.match(direAvis({ ...vide, kind: 'schedule', detail: 'inconnu' }).texte, /la semaine prochaine/)
  assert.match(direAvis({ ...vide, kind: 'expiry', after: 3 }).texte, /^3 analyses vont être effacées bientôt/)
  assert.match(direAvis({ ...vide, kind: 'expiry', after: 1 }).texte, /^Une analyse va être effacée/)
})
test('un texte tient dans l\'image, et la coupure se voit', () => {
  const mesurer = (t: string) => t.length
  assert.deepEqual(couperEnLignes('un deux trois', 8, 3, mesurer), ['un deux', 'trois'])
  const lignes = couperEnLignes('un deux trois quatre cinq', 8, 2, mesurer)
  assert.equal(lignes.length, 2)
  assert.match(lignes[1]!, /…$/)
  assert.ok(lignes.every(l => l.length <= 8))
})
test('les nombres et les mois suivent la langue de la page', () => {
  assert.equal(nombre(-4764.4), '−4\u00a0764')
  parler('en')
  assert.equal(nombre(-4764.4), '−4,764')
  assert.equal(nombre(12.5), '12.5')
  assert.equal(periode('2025-03-01', 'month'), 'March 2025')
})
test('les sous-titres se suivent sans trou sur soixante secondes', () => {
  SCENES.forEach(([debut], i) => assert.equal(debut, i ? SCENES[i - 1]![1] : 0))
  assert.equal(SCENES.at(-1)![1], 60)
})
test('l\'application hors ligne ne garde que sa page de secours', () => {
  const sw = readFileSync(new URL('../public/sw.js', import.meta.url), 'utf8')
  assert.equal(sw.match(/\.add\(/g)?.length, 1)
  assert.doesNotMatch(sw, /\.put\(|addAll/)
  const secours = readFileSync(new URL('../public/hors-ligne.html', import.meta.url), 'utf8')
  assert.doesNotMatch(secours, /https?:|src=/)
})
