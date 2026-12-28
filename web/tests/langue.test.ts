/* La version anglaise : aucun texte oublié, aucune traduction orpheline, et des liens qui restent dans leur langue. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { compileTemplate, parse } from 'vue/compiler-sfc'
import { transformations } from '../app/langue/compilateur.ts'
import mots from '../app/langue/en.ts'
import { cle, jumelle, TRADUITS, versAnglais } from '../app/langue/perimetre.ts'

/* Les textes du gabarit, puis ceux que le script ou une expression passent à t('…'). */
export function textesDe(fichier: string) {
  const filename = fileURLToPath(new URL(`../app/${fichier}`, import.meta.url)), source = readFileSync(filename, 'utf8'), vus = new Set<string>()
  const { descriptor } = parse(source, { filename })
  if (descriptor.template) {
    compileTemplate({ id: 'x', filename, source: descriptor.template.content, ast: descriptor.template.ast, compilerOptions: { expressionPlugins: ['typescript'], nodeTransforms: transformations(t => vus.add(t)) as never } })
  }
  for (const [, texte] of source.matchAll(/(?<![\w.])\$?t\('((?:[^'\\]|\\.)+)'/g)) vus.add(cle(texte!.replace(/\\u00a0/g, ' ').replace(/\\(.)/g, '$1')))
  return vus
}

test('chaque texte des pages anglaises est traduit', () => {
  const manquants = TRADUITS.flatMap(f => [...textesDe(f)].filter(t => !(t in mots)).map(t => `${f} : ${t}`))
  assert.deepEqual(manquants, [])
})
test('une traduction garde les valeurs à placer, et aucun français', () => {
  for (const [fr, en] of Object.entries(mots)) {
    assert.deepEqual(en.match(/\{\w+\}/g)?.sort(), fr.match(/\{\w+\}/g)?.sort(), fr)
    assert.equal(cle(fr), fr)
    // Une ville garde son nom, et un exemple d'appel garde ses mots : le moteur les attend ainsi.
    assert.doesNotMatch(en.replace(/Bouaké|\{"[^]*\}/g, ''), /[éèêàùçœ«»]|\b(le|les|une|des|est|vous|pour|avec)\b/i, en)
  }
})
test('un lien reste dans sa langue quand la page existe', () => {
  assert.equal(versAnglais('/documentation#ia'), '/en/docs#ia')
  assert.equal(versAnglais('/demo?vue=decisions'), '/demo?vue=decisions')
  assert.equal(jumelle('/en/case-study/'), '/etude-de-cas')
  assert.equal(jumelle('/'), '/en')
  assert.equal(jumelle('/demo'), undefined)
})
