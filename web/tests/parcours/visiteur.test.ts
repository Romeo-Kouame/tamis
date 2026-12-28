/* Ce qu'un visiteur voit et envoie : la connexion, la frise de la démo, les ancres, le contact et les nouvelles.
   Mêmes variables que parcours.test.ts, qui doit être passé avant. Sans 3D : le site doit aussi vivre sans elle,
   et un ordinateur sans carte graphique la prépare trop lentement pour ces mesures de temps. */
import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { type Browser, type BrowserContext, chromium, type Page } from 'playwright-core'

const { SITE = 'http://127.0.0.1:3111', EMAIL = 'moi@exemple.test', MOT_DE_PASSE = 'mot-de-passe-test' } = process.env
let navigateur: Browser, contexte: BrowserContext, page: Page
const erreurs: string[] = []
before(async () => {
  navigateur = await chromium.launch({ channel: 'chrome', args: ['--disable-3d-apis'] })
  contexte = await navigateur.newContext({ viewport: { width: 1366, height: 768 }, colorScheme: 'light', reducedMotion: 'reduce' })
  await contexte.addInitScript(() => localStorage.setItem('tamis-cookies', JSON.stringify({ choix: 'non', le: Date.now() })))
  await contexte.addInitScript(() => localStorage.setItem('tamis-visite', '1'))
  page = await contexte.newPage()
  page.on('pageerror', e => erreurs.push(e.message))
})
after(() => navigateur?.close())
const aller = async (chemin: string) => {
  await page.goto(SITE + chemin)
  await page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { polling: 50 })
}

test('la connexion tient dans l\'écran, sans pied de page ni bouton flottant', async () => {
  for (const [width, height] of [[1265, 551], [1366, 700], [1920, 950], [820, 1100], [390, 780], [360, 600]] as const) {
    await page.setViewportSize({ width, height })
    await aller('/connexion')
    const bouton = (await page.getByRole('button', { name: 'Se connecter' }).boundingBox())!
    assert.ok(bouton.y + bouton.height < height, `${width} × ${height} : bouton visible`)
    assert.equal(await page.evaluate(() => document.documentElement.scrollHeight - innerHeight), 0, `${width} × ${height} : aucun défilement`)
  }
  assert.equal(await page.locator('footer').count(), 0)
  assert.equal(await page.getByRole('button', { name: 'Aide' }).count(), 0)
  await page.setViewportSize({ width: 1366, height: 768 })
})

test('une erreur s\'efface seule après cinq secondes, sauf pendant sa lecture', async () => {
  await aller('/connexion')
  await page.getByLabel('Email').fill('personne@exemple.test')
  await page.getByLabel('Mot de passe', { exact: true }).fill('un-mauvais-mot-de-passe')
  await page.keyboard.press('Enter')
  const erreur = page.getByRole('alert').filter({ hasText: 'Adresse ou mot de passe incorrect.' })
  await erreur.waitFor()
  assert.equal(await page.evaluate(() => document.documentElement.scrollHeight - innerHeight), 0)
  await erreur.hover()
  await page.waitForTimeout(5600)
  assert.equal(await erreur.count(), 1)
  await page.mouse.move(5, 5)
  await erreur.waitFor({ state: 'detached', timeout: 6000 })
})

test('la frise situe chaque étape de la démo, et un onglet amène à sa partie', async () => {
  await aller('/demo')
  const frise = page.getByRole('navigation', { name: 'Étapes de l\'analyse' }), ici = frise.locator('[aria-current=step]')
  assert.equal(await frise.getByRole('listitem').count(), 7)
  assert.match(await ici.innerText(), /Vérifier/)
  await frise.getByRole('button', { name: /^Décider/ }).click()
  await page.getByRole('heading', { name: 'Vos données en bref' }).waitFor()
  assert.match(await ici.innerText(), /Décider/)
  await page.getByRole('navigation', { name: 'Parties du résultat' }).getByRole('button', { name: 'Tableau de bord' }).click()
  await page.waitForURL(u => u.hash === '#tableau-de-bord')
  assert.match(await ici.innerText(), /Explorer/)
  // Les onglets se posent juste sous la frise ; les mesures et les filtres suivent.
  const enPlace = (page: Page) => page.waitForFunction(() => {
    const bord = (s: string) => document.querySelector(s)?.getBoundingClientRect()
    return Math.abs((bord('.zone')?.top ?? NaN) - (bord('.frise')?.bottom ?? NaN) - 16) < 3
  }, undefined, { polling: 50 })
  await enPlace(page)
  await page.locator('.filtres select').first().waitFor()
  // Un filtre ne fait pas bouger la page.
  await page.mouse.wheel(0, 500)
  await page.waitForTimeout(300)
  const avant = await page.evaluate(() => scrollY)
  // Clic direct : celui de Playwright fait d'abord défiler la page lui-même.
  await page.locator('.mesures').getByRole('button', { name: /^Montant/ }).evaluate((b: HTMLElement) => b.click())
  await page.waitForURL(u => u.searchParams.get('m') === 'm6')
  await page.waitForTimeout(300)
  assert.equal(await page.evaluate(() => scrollY), avant)
  // La même adresse, ouverte ailleurs, mène au même endroit.
  const ailleurs = await contexte.newPage()
  await ailleurs.goto(page.url())
  await enPlace(ailleurs)
  await ailleurs.close()
})

test('un mot souligné s\'explique au survol et au clavier', async () => {
  await aller('/demo?vue=corrections')
  const bulle = page.getByRole('tooltip')
  // La bulle se ferme si la page défile : l'amener à l'écran d'abord, la survoler ensuite.
  const doublons = page.getByRole('button', { name: /^Pourquoi, et que choisir\s\? Supprimer 13 doublons/ }).first()
  await doublons.scrollIntoViewIfNeeded()
  await page.waitForTimeout(400)
  await doublons.hover()
  await bulle.getByText('Lignes en double').waitFor()
  await page.keyboard.press('Escape')
  await bulle.waitFor({ state: 'hidden' })
})

test('« Ligne par ligne » se lit avec ses axes et sa conclusion', async () => {
  await aller('/demo?vue=tableau')
  await page.getByRole('button', { name: 'Détaillé' }).click()
  const grains = page.locator('#grains')
  await grains.getByText(/le plus bas est «\sSavon parfumé\s»/).waitFor()
  await grains.locator('.noms span', { hasText: 'Savon parfumé' }).hover()
  await grains.getByText(/Toutes sont négatives/).waitFor()
  await grains.getByRole('button', { name: 'Lien' }).click()
  await grains.locator('.nom-x').waitFor()
  await grains.locator('.zone').press('ArrowRight')
  await grains.locator('.bulle .situe').waitFor()
})

test('un message et une inscription arrivent au propriétaire, et une désinscription efface l\'adresse', async () => {
  await aller('/contact')
  const formulaire = page.locator('main form')
  await formulaire.getByLabel('Votre nom').fill('Awa Koné')
  await formulaire.getByLabel('Votre e-mail').fill('awa@exemple.test')
  await formulaire.getByLabel('Votre message').fill('Bonjour, vos décisions sont claires.')
  const envoyer = page.getByRole('button', { name: 'Envoyer le message' })
  await envoyer.click()
  assert.equal(new URL(page.url()).pathname, '/contact') // sans accord, rien ne part
  await formulaire.getByRole('checkbox').check()
  await envoyer.dblclick()
  await page.getByRole('heading', { name: 'Merci, votre message est arrivé' }).waitFor({ timeout: 30_000 })
  const nouvelles = page.getByRole('form', { name: 'Recevoir les nouvelles' })
  await nouvelles.getByLabel('Votre e-mail, pour les nouvelles').fill('awa@exemple.test')
  await nouvelles.getByRole('checkbox').check()
  await nouvelles.getByRole('button', { name: 'M\'inscrire' }).click()
  await page.getByText('Merci, c\'est noté.').waitFor()

  await aller('/connexion?suite=/messages')
  await page.getByLabel('Email').fill(EMAIL)
  await page.getByLabel('Mot de passe', { exact: true }).fill(MOT_DE_PASSE)
  await page.keyboard.press('Enter')
  await page.getByRole('heading', { name: '1 message à lire' }).waitFor()
  assert.match((await page.getByRole('link', { name: 'Répondre à Awa Koné' }).getAttribute('href'))!, /^mailto:awa%40exemple\.test/)
  await page.getByRole('heading', { name: '1 personne suit les nouvelles' }).waitFor()
  await page.getByRole('button', { name: 'Effacer le message de Awa Koné' }).click()
  await page.getByRole('button', { name: 'Effacer', exact: true }).click()
  await page.getByRole('heading', { name: 'Aucun message en attente' }).waitFor()

  await aller('/desinscription')
  await page.locator('main').getByLabel('Votre e-mail').fill('AWA@exemple.test')
  await page.getByRole('button', { name: 'Me désinscrire' }).click()
  await page.getByRole('heading', { name: 'C\'est fait' }).waitFor()
  await aller('/messages')
  await page.getByRole('heading', { name: 'Personne ne suit encore les nouvelles' }).waitFor()
  // Transmise depuis l'assistant, dans parcours.test.ts : le propriétaire la lit, puis l'efface.
  await page.getByText('Je dois payer combien', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Effacer la question Je dois payer combien' }).click()
  await page.getByText(/^Aucune question transmise/).waitFor()
})

test('le fichier choisi donne des questions à poser', async () => {
  await aller('/analyses/nouvelle')
  const csv = `Date;Produit;Ville;Montant\n${Array.from({ length: 12 }, (_, i) => `0${i % 9 + 1}/01/2025;${i % 2 ? 'Riz' : 'Café'};${i % 3 ? 'Man' : 'Abidjan'};${100 + i}\n`).join('')}`
  await page.locator('input[type=file]').setInputFiles({ name: 'ventes.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
  await page.getByRole('button', { name: /^Quelles valeurs de «\sProduit\s»/ }).click()
  assert.equal(await page.getByRole('textbox', { name: 'Votre question' }).inputValue(), 'Quelles valeurs de « Produit » font baisser « Montant » ?')
  assert.deepEqual(erreurs, [])
})
