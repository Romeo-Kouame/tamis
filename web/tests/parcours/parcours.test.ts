/* Le parcours complet dans un vrai navigateur, avec la vraie API et une vraie base.
   Variables : SITE, EMAIL, MOT_DE_PASSE, et CAPTURES pour garder des images. */
import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { type Browser, type BrowserContext, chromium, type Page } from 'playwright-core'

const { SITE = 'http://127.0.0.1:3111', EMAIL = 'moi@exemple.test', MOT_DE_PASSE = 'mot-de-passe-test', CAPTURES } = process.env
const FICHIER = fileURLToPath(new URL('../../../datasets/ventes.csv', import.meta.url))
let navigateur: Browser, contexte: BrowserContext, p: Page
const erreurs: string[] = []

before(async () => {
  navigateur = await chromium.launch({ channel: 'chrome' })
  contexte = await navigateur.newContext({ viewport: { width: 1366, height: 768 }, colorScheme: 'light', reducedMotion: 'reduce', acceptDownloads: true })
  p = await contexte.newPage()
  p.on('pageerror', e => erreurs.push(e.message))
})
after(() => navigateur?.close())
const garder = async (nom: string) => {
  if (!CAPTURES) return
  await p.waitForTimeout(400)
  await p.screenshot({ path: `${CAPTURES}/${nom}.png`, fullPage: true })
}
const lire = (texte: string | RegExp) => p.getByText(texte).first().waitFor({ timeout: 60_000 })

test('une page privée renvoie à la connexion, puis revient', async () => {
  await p.goto(`${SITE}/cles`)
  await p.waitForURL('**/connexion?suite=/cles')
  await p.getByLabel('Email').fill(EMAIL)
  await p.getByLabel('Mot de passe').fill('un-mauvais-mot-de-passe')
  await p.getByRole('button', { name: 'Se connecter' }).click()
  await lire('Identifiants incorrects.')
  assert.equal(await p.getByLabel('Email').inputValue(), EMAIL)
  await garder('connexion')
  await p.getByLabel('Mot de passe').fill(MOT_DE_PASSE)
  await p.keyboard.press('Enter')
  await p.waitForURL(u => u.pathname === '/cles')
  const cookie = (await contexte.cookies()).find(c => c.name === 'tamis_session')!
  assert.ok(cookie.httpOnly && cookie.sameSite === 'Strict')
})

test('une clé est montrée une fois, puis révoquée', async () => {
  await p.getByRole('button', { name: 'Créer une clé' }).click()
  await p.getByLabel('Nom').fill('Awa')
  await p.getByRole('button', { name: 'Créer la clé' }).click()
  const cle = await p.locator('.secret code').innerText()
  assert.match(cle, /^tamis_/)
  await garder('cle')
  await p.getByRole('button', { name: 'J\'ai copié la clé' }).click()
  await p.locator('.secret').waitFor({ state: 'detached' })
  await p.getByRole('heading', { name: 'Awa' }).waitFor()
  assert.ok(!(await p.content()).includes(cle))
  await garder('cles')
  await p.getByRole('button', { name: 'Révoquer la clé Awa' }).click()
  assert.equal(await p.evaluate(() => document.activeElement?.textContent), 'Annuler')
  await p.getByRole('button', { name: 'Révoquer', exact: true }).click()
  await lire('clé révoquée')
})

test('un fichier refusé ne part pas', async () => {
  await p.getByRole('link', { name: 'Analyses' }).click()
  await p.getByRole('link', { name: 'Lancer ma première analyse' }).waitFor()
  await garder('vide')
  await p.getByRole('link', { name: 'Lancer ma première analyse' }).click()
  await p.locator('input[type=file]').setInputFiles({ name: 'photo.png', mimeType: 'image/png', buffer: Buffer.from('x') })
  await lire('Format non accepté')
  await p.locator('input[type=file]').setInputFiles({ name: 'faux.csv', mimeType: 'text/csv', buffer: Buffer.from('%PDF-1.7\0\0\0') })
  await p.getByRole('button', { name: 'Lancer l\'analyse' }).click()
  await lire('Ce fichier est un PDF')
  await garder('refus')
})

test('du fichier au résultat, avec validation', async () => {
  await p.locator('input[type=file]').setInputFiles(FICHIER)
  await p.getByRole('textbox', { name: 'Votre question' }).fill('Quels produits dois-je arrêter ?')
  await garder('nouvelle')
  await p.getByRole('button', { name: 'Lancer l\'analyse' }).click()
  await p.waitForURL(/analyses\/[0-9a-f-]{36}$/, { timeout: 60_000 })
  await garder('suivi')
  await lire('Tamis a-t-il bien compris vos colonnes ?')
  await garder('types')
  await p.getByRole('button', { name: 'Continuer' }).click()
  await lire('Que faut-il corriger ?')
  const lancer = p.getByRole('button', { name: 'Appliquer et analyser' })
  assert.ok(await lancer.isDisabled())
  await p.getByRole('button', { name: 'Accepter' }).first().click()
  await garder('corrections')
  await p.getByRole('button', { name: 'Tout refuser' }).click()
  await lancer.click()
  await p.getByRole('button', { name: 'Tableau de bord' }).waitFor({ timeout: 120_000 })
  await garder('decisions')
  await p.reload()
  await p.getByRole('button', { name: 'Exports' }).click()
  const [recu] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: 'Télécharger : Rapport' }).click()])
  assert.match(recu.suggestedFilename(), /rapport\.pdf$/)
  await garder('exports')
  await p.getByRole('button', { name: 'Tableau de bord' }).click()
  await garder('tableau')
})

test('coupure, double-clic et session expirée : une seule analyse, rien de perdu', async () => {
  await p.goto(`${SITE}/analyses/nouvelle`)
  await p.locator('input[type=file]').setInputFiles({ name: 'petit.csv', mimeType: 'text/csv', buffer: Buffer.from(`Produit;Montant\n${'Riz;10\nCafé;12\n'.repeat(20)}`) })
  // Le serveur reçoit le fichier, mais sa réponse se perd en route.
  await p.route('**/v1/jobs', async (r) => {
    await r.fetch()
    await r.abort()
  }, { times: 1 })
  await p.getByRole('button', { name: 'Lancer l\'analyse' }).dblclick()
  await lire('L\'envoi a échoué')
  await p.getByRole('button', { name: 'Réessayer l\'envoi' }).dblclick()
  await p.waitForURL(/analyses\/[0-9a-f-]{36}$/, { timeout: 60_000 })
  const adresse = p.url()
  await contexte.clearCookies()
  await p.waitForURL(u => u.pathname === '/connexion', { timeout: 30_000 }).catch(() => p.reload())
  await p.waitForURL(u => u.pathname === '/connexion')
  await p.getByLabel('Email').fill(EMAIL)
  await p.getByLabel('Mot de passe').fill(MOT_DE_PASSE)
  await p.keyboard.press('Enter')
  await p.waitForURL(adresse)
  await p.getByRole('link', { name: 'Analyses', exact: true }).first().click()
  await p.locator('.liste li').first().waitFor()
  assert.equal(await p.locator('.liste li').count(), 2)
  await p.getByRole('button', { name: /^Supprimer l'analyse « petit.csv »/ }).click()
  await p.getByRole('button', { name: 'Supprimer', exact: true }).click()
  await p.locator('.liste li').nth(1).waitFor({ state: 'detached' })
})

test('la liste garde l\'analyse, puis la supprime', async () => {
  await p.getByRole('link', { name: 'Analyses', exact: true }).first().click()
  await lire('Terminée')
  await garder('liste')
  await p.getByRole('button', { name: /^Supprimer l'analyse/ }).first().click()
  await p.getByRole('button', { name: 'Supprimer', exact: true }).click()
  await p.getByRole('link', { name: 'Lancer ma première analyse' }).waitFor()
  await p.getByRole('button', { name: 'Déconnexion' }).click()
  await p.waitForURL(`${SITE}/`)
  await p.goto(`${SITE}/analyses`)
  await p.waitForURL('**/connexion?suite=/analyses')
  assert.deepEqual(erreurs, [])
})
