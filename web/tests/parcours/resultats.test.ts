/* Ce qu'on fait d'un résultat : l'interroger, le comparer, le partager. Et demander une clé.
   Mêmes variables que parcours.test.ts, qui doit être passé avant. */
import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { type Browser, type BrowserContext, chromium, type Page } from 'playwright-core'

const { SITE = 'http://127.0.0.1:3111', EMAIL = 'moi@exemple.test', MOT_DE_PASSE = 'mot-de-passe-test', CAPTURES } = process.env
let navigateur: Browser, contexte: BrowserContext, p: Page
const erreurs: string[] = [], analyses: string[] = []

const ouvrir = async () => {
  const c = await navigateur.newContext({ viewport: { width: 1366, height: 768 }, colorScheme: 'light', reducedMotion: 'reduce' })
  await c.addInitScript(() => location.origin !== 'null' && localStorage.setItem('tamis-cookies', JSON.stringify({ choix: 'non', le: Date.now() })))
  c.on('page', page => page.on('pageerror', e => erreurs.push(e.message)))
  return c
}
before(async () => {
  navigateur = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] })
  contexte = await ouvrir()
  p = await contexte.newPage()
})
after(() => navigateur?.close())
const garder = async (nom: string, page = p) => {
  if (!CAPTURES) return
  await page.waitForTimeout(400)
  await page.screenshot({ path: `${CAPTURES}/${nom}.png`, fullPage: true })
}
/* Un mois de ventes : le montant du riz change d'un fichier à l'autre, le café reste stable. */
const ventes = (mois: string, riz: number) => Buffer.from(`Date;Produit;Ville;Montant\n${Array.from({ length: 28 }, (_, i) => {
  const jour = `${String(i + 1).padStart(2, '0')}/${mois}/2025`, ville = i % 2 ? 'Bouaké' : 'Abidjan'
  return `${jour};Riz;${ville};${riz + i}\n${jour};Café;${ville};${50 + i}\n`
}).join('')}`)

test('deux mois de ventes sont analysés sans pause', async () => {
  await p.goto(`${SITE}/connexion?suite=/analyses/nouvelle`)
  await p.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__)
  await p.getByLabel('Email').fill(EMAIL)
  await p.getByLabel('Mot de passe').fill(MOT_DE_PASSE)
  await p.keyboard.press('Enter')
  for (const [nom, mois, riz] of [['janvier.csv', '01', 100], ['fevrier.csv', '02', 200]] as const) {
    await p.waitForURL('**/analyses/nouvelle')
    await p.locator('input[type=file]').setInputFiles({ name: nom, mimeType: 'text/csv', buffer: ventes(mois, riz) })
    await p.getByRole('radio', { name: /^Automatique/ }).check()
    await p.getByRole('checkbox', { name: /^Explications par IA/ }).uncheck()
    await p.getByRole('button', { name: 'Lancer l\'analyse' }).click()
    await p.getByRole('button', { name: 'Tableau de bord' }).waitFor({ timeout: 90_000 })
    analyses.push(new URL(p.url()).pathname.split('/').at(-1)!)
    if (analyses.length < 2) await p.goto(`${SITE}/analyses/nouvelle`)
  }
})

test('une question reçoit un chiffre calculé, ou un aveu', async () => {
  const boite = p.getByRole('region', { name: 'Poser une question sur ce résultat' })
  const question = boite.getByRole('textbox', { name: 'Une question sur ces données ?' })
  await question.fill('Quel produit a le plus fort montant ?')
  await p.keyboard.press('Enter')
  // Riz : 28 ventes de 200 à 227.
  await boite.locator('.dite', { hasText: /Riz.*5\s978/ }).waitFor()
  await garder('question')
  await question.fill('Quel temps fera-t-il demain ?')
  await p.keyboard.press('Enter')
  await boite.locator('.exemples button').first().waitFor()
  await question.fill('Quel produit a le plus fort montant ?')
  await p.keyboard.press('Enter')
  await boite.getByRole('button', { name: /^Riz/ }).click()
  await p.waitForURL(u => u.searchParams.get('vue') === 'tableau')
  await p.getByText(/^28 lignes sélectionnées/).waitFor()
})

test('la démo répond aussi, sans compte', async () => {
  const page = await contexte.newPage()
  await page.goto(`${SITE}/demo?vue=decisions`)
  const boite = page.getByRole('region', { name: 'Poser une question sur ce résultat' })
  await page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__)
  await boite.getByRole('textbox').fill('Quel produit a la plus faible marge ?')
  await boite.getByRole('button', { name: 'Demander' }).click()
  await boite.locator('.dite', { hasText: /Savon parfumé/ }).waitFor({ timeout: 30_000 })
  await page.close()
})

test('deux analyses se comparent, et l\'adresse garde le choix', async () => {
  await p.goto(`${SITE}/comparer?avant=${analyses[0]}&apres=${analyses[1]}`)
  await p.getByRole('heading', { name: 'Les chiffres' }).waitFor()
  const montant = p.getByRole('row').filter({ has: p.getByRole('rowheader', { name: 'Montant', exact: true }) })
  // 28 × (100 + 50) + 2 × 378 = 4 956, puis 7 756.
  assert.match((await montant.first().innerText()).replace(/\s/g, ' '), /4 956.*7 756.*\+56,5/)
  await garder('comparer')
  await p.getByRole('button', { name: 'Inverser' }).click()
  await p.waitForURL(u => u.searchParams.get('avant') === analyses[1])
  await p.getByText(/7\s756/).first().waitFor()
})

test('un lien partagé s\'ouvre sans compte, en lecture seule, puis se coupe', async () => {
  await p.goto(`${SITE}/analyses/${analyses[1]}`)
  await p.getByRole('button', { name: 'Partager' }).click()
  await p.getByText(/seront lisibles/).waitFor() // les colonnes visibles sont annoncées avant
  await p.getByRole('button', { name: 'Créer le lien' }).click()
  const lien = await p.locator('.secret code').innerText()
  assert.match(lien, /\/partage#partage_/)
  await garder('partager')
  const autre = await ouvrir(), page = await autre.newPage(), demandes: string[] = []
  page.on('request', r => demandes.push(r.url()))
  await page.goto(SITE + new URL(lien).pathname + new URL(lien).hash)
  await page.getByText(/^fevrier.csv/).waitFor({ timeout: 30_000 })
  // Le jeton reste dans le corps de la demande, jamais dans une adresse envoyée.
  assert.ok(demandes.length && demandes.every(u => !u.split('#')[0]!.includes('partage_')))
  assert.equal(await page.getByRole('button', { name: 'Exports' }).count(), 0)
  await page.getByRole('button', { name: 'Tableau de bord' }).click()
  await page.getByRole('heading', { name: /^Montant par jour|^Montant par/ }).first().waitFor()
  assert.ok(page.url().includes('#partage_'))
  await garder('partage', page)
  await p.getByRole('button', { name: 'Couper le lien' }).click()
  await p.getByRole('button', { name: 'Créer le lien' }).waitFor()
  await page.reload()
  await page.getByRole('heading', { name: 'Ce lien ne fonctionne plus' }).waitFor()
  await autre.close()
  await p.getByRole('button', { name: 'Fermer' }).click()
})

test('une demande de clé arrive au propriétaire, qui l\'efface', async () => {
  const autre = await ouvrir(), page = await autre.newPage()
  await page.goto(`${SITE}/demander-une-cle`)
  await page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__)
  await page.getByLabel('Votre nom').fill('Aïcha Traoré')
  await page.getByLabel('Votre e-mail').fill('aicha@exemple.test')
  await page.getByLabel('Que voulez-vous analyser ?').fill('Les ventes de ma boutique, mois par mois.')
  const envoyer = page.getByRole('button', { name: 'Envoyer ma demande' })
  // Sans accord, rien ne part.
  await envoyer.click()
  assert.equal(new URL(page.url()).pathname, '/demander-une-cle')
  await page.getByRole('checkbox').check()
  await envoyer.dblclick()
  await page.getByRole('heading', { name: 'Merci, votre demande est arrivée' }).waitFor({ timeout: 30_000 })
  await autre.close()
  await p.goto(`${SITE}/cles`)
  await p.getByRole('heading', { name: '1 demande à lire' }).waitFor()
  await garder('demandes')
  await p.getByRole('button', { name: 'Créer sa clé' }).click()
  assert.equal(await p.getByLabel('Nom').inputValue(), 'Aïcha Traoré')
  await p.getByRole('button', { name: 'Annuler' }).click()
  await p.getByRole('button', { name: 'Effacer la demande de Aïcha Traoré' }).click()
  await p.getByRole('button', { name: 'Effacer', exact: true }).click()
  await p.getByRole('heading', { name: '1 demande à lire' }).waitFor({ state: 'detached' })
  assert.deepEqual(erreurs, [])
})
