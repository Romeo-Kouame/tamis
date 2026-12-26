import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { controler } from '../app/utils/controle.ts'
import { MODELES } from '../app/utils/modeles.ts'
import { lireCsv, lireDebut, lireJson, questionsPour } from '../app/utils/proposer.ts'

const regarder = (csv: string, tout = true, feuilles = 1) => controler({ lignes: lireCsv(csv), feuilles, tout })
const titres = (csv: string) => regarder(csv).remarques.map(r => r.titre)
const corps = Array.from({ length: 40 }, (_, i) => `Man;${i};x`).join('\n') + '\n'

test('un fichier propre n\'a aucune remarque', () => {
  const c = regarder('ville;prix;note\n' + corps)
  assert.deepEqual(c.remarques, [])
  assert.deepEqual([c.vues, c.lignes.length, c.entete], [40, 3, ['ville', 'prix', 'note']])
})
test('les défauts courants sont nommés, avec un conseil', () => {
  assert.deepEqual(titres('ville;;note\n' + corps), ['Une colonne sans titre'])
  assert.match(regarder('ville;;note\n' + corps).remarques[0]!.conseil, /la 2e.*colonne_2/)
  assert.deepEqual(titres('ville;prix;note;stock\n' + corps.replaceAll('\n', ';\n')), ['Une colonne vide'])
  assert.deepEqual(titres('ville;Ville;note\n' + corps), ['Des titres en double'])
  assert.deepEqual(titres(corps), ['Les titres des colonnes semblent manquer'])
  assert.deepEqual(titres('Nom du client;prix;note\n' + corps), ['Des informations personnelles'])
  assert.deepEqual(titres('ville;prix;note\nMan;1;x\nMan;2;x\n'), ['Peu de lignes'])
  assert.deepEqual(titres('ville;prix;note\n' + corps + 'Total;780;\n'), ['La dernière ligne est un total'])
  assert.deepEqual(titres('ville;prix;note\n'), ['Aucune donnée sous les titres'])
})
test('un titre au-dessus du tableau et plusieurs feuilles sont de simples informations', () => {
  const c = regarder('Ventes de mars;;\nville;prix;note\n' + corps)
  assert.deepEqual(c.remarques.map(r => [r.titre, r.attention]), [['Une ligne au-dessus du tableau', false]])
  assert.deepEqual(c.entete, ['ville', 'prix', 'note'])
  assert.deepEqual(controler({ lignes: [], feuilles: 3, tout: false }).remarques.map(r => r.titre), ['Ce classeur a 3 feuilles'])
})
test('un JSON se lit comme un tableau', () => {
  const attendu = [['ville', 'prix'], ['Man', '3'], ['Gôh', '']]
  assert.deepEqual(lireJson('[{"ville":"Man","prix":3},{"ville":"Gôh"}]'), attendu)
  assert.deepEqual(lireJson('{"n":2,"lignes":[{"ville":"Man","prix":3},{"ville":"Gôh","prix":null}]}'), attendu)
  assert.throws(() => lireJson('{'))
})

const dossier = new URL('../public/modeles/', import.meta.url)
test('chaque exemple se lit, donne des questions et n\'a rien à corriger', async () => {
  assert.equal(readdirSync(dossier).length, 2 * MODELES.length)
  for (const { id } of MODELES) {
    const f = new File([readFileSync(new URL(`exemple-${id}.csv`, dossier))], `${id}.csv`)
    const debut = await lireDebut(f), c = controler(debut)
    assert.deepEqual(c.remarques.filter(r => r.attention), [], id)
    assert.ok((await questionsPour(f)).length > 1, id)
    const modele = await lireDebut(new File([readFileSync(new URL(`modele-${id}.xlsx`, dossier))], 'm.xlsx'))
    assert.deepEqual(modele.lignes[0], debut.lignes[0], `les titres du modèle ${id}`)
  }
})
