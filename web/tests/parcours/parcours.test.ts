/* Le parcours complet dans un vrai navigateur, avec la vraie API et une vraie base.
   Variables : SITE, EMAIL, MOT_DE_PASSE, et CAPTURES pour garder des images. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { type Browser, type BrowserContext, chromium, type Page } from 'playwright-core'

const { SITE = 'http://127.0.0.1:3111', EMAIL = 'moi@exemple.test', MOT_DE_PASSE = 'mot-de-passe-test', CAPTURES } = process.env
const FICHIER = fileURLToPath(new URL('../../../datasets/ventes.csv', import.meta.url))
let navigateur: Browser, contexte: BrowserContext, p: Page
const erreurs: string[] = []

before(async () => {
  navigateur = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] })
  contexte = await navigateur.newContext({ viewport: { width: 1366, height: 768 }, colorScheme: 'light', reducedMotion: 'reduce', acceptDownloads: true })
  // La question sur les cookies a son propre test, dans un contexte neuf.
  await contexte.addInitScript(() => localStorage.setItem('tamis-cookies', JSON.stringify({ choix: 'non', le: Date.now() })))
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

test('chaque page exécute ses scripts, et aucun autre', async () => {
  const page = await contexte.newPage(), bloques: string[] = []
  page.on('console', m => { if (m.text().includes('Content Security Policy')) bloques.push(m.text()) })
  for (const chemin of ['/', '/demo', '/etude-de-cas', '/partage', '/contact', '/demander-une-cle', '/documentation', '/essai', '/confidentialite', '/connexion', '/nulle-part']) {
    bloques.length = 0
    await page.goto(SITE + chemin)
    // Nuxt a pris la main : ses propres scripts passent.
    await page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { timeout: 20_000, polling: 50 })
    assert.deepEqual(bloques, [], chemin)
    const glisse = await page.evaluate(() => {
      const script = document.createElement('script')
      script.textContent = 'window.glisse = true'
      document.body.append(script)
      const image = document.createElement('div')
      image.innerHTML = '<img src="data:," onerror="window.glisse = true">'
      document.body.append(image)
      return new Promise(fini => setTimeout(() => fini('glisse' in window), 200))
    })
    assert.equal(glisse, false, chemin)
  }
  await page.close()
})

test('une page privée renvoie à la connexion, puis revient', async () => {
  await p.goto(`${SITE}/cles`)
  await p.waitForURL('**/connexion?suite=/cles')
  await p.getByRole('button', { name: 'J\'ai un mot de passe' }).click()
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
  await lire('Vérifiez la lecture des colonnes')
  await garder('types')
  await p.getByRole('button', { name: 'Continuer' }).click()
  await lire('Que faut-il corriger ?')
  const lancer = p.getByRole('button', { name: 'Appliquer et analyser' })
  assert.ok(await lancer.isDisabled())
  await p.getByRole('button', { name: 'Accepter' }).first().click()
  await garder('corrections')
  await p.getByRole('button', { name: 'Tout refuser' }).click()
  await p.getByLabel(/^Retenir ces choix/).check()
  await lancer.click()
  await p.getByRole('button', { name: 'Tableau de bord' }).waitFor({ timeout: 120_000 })
  await garder('decisions')
  await p.reload()
  await p.getByRole('button', { name: 'Exports' }).click()
  const [recu] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: 'Télécharger : Rapport' }).click()])
  assert.match(recu.suggestedFilename(), /rapport\.pdf$/)
  const [diapos] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: 'Télécharger : Présentation' }).click()])
  assert.match(diapos.suggestedFilename(), /presentation\.pptx$/)
  await garder('exports')
  await p.getByRole('button', { name: 'Tableau de bord' }).click()
  await p.getByRole('heading', { name: 'Ligne par ligne' }).waitFor()
  const [image] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: /^Image/ }).first().click()])
  assert.match(image.suggestedFilename(), /^tamis-.+\.png$/)
  assert.equal(readFileSync(await image.path()).subarray(1, 4).toString(), 'PNG')
  await garder('tableau')
  await p.getByRole('button', { name: 'Qualité' }).click()
  await p.getByRole('heading', { name: 'Ce que chaque ligne est devenue' }).waitFor()
  await garder('qualite')
})

test('le fichier suivant reprend les choix retenus, sans les appliquer seul', async () => {
  await p.goto(`${SITE}/analyses/nouvelle`)
  const lignes = readFileSync(FICHIER, 'utf8').trim().split('\n')
  await p.locator('input[type=file]').setInputFiles({ name: 'mois-suivant.csv', mimeType: 'text/csv', buffer: Buffer.from(lignes.slice(0, -40).join('\n')) })
  await p.getByRole('button', { name: 'Lancer l\'analyse' }).click()
  await lire('Vérifiez la lecture des colonnes')
  assert.ok(await p.getByLabel(/^Retenir ces choix/).isChecked())
  await p.getByRole('button', { name: 'Continuer' }).click()
  await lire('Que faut-il corriger ?')
  await p.getByText(/reprises? de «\sventes\.csv\s»/).waitFor()
  await p.getByText('Comme la dernière fois : refusée.').first().waitFor()
  await garder('reprises')
  await p.getByRole('button', { name: 'Oublier ces choix' }).click()
  await p.getByRole('button', { name: 'Oublier', exact: true }).click()
  await p.getByText(/réponses attendues/).waitFor()
  assert.ok(await p.getByRole('button', { name: 'Appliquer et analyser' }).isDisabled())
  // L'analyse n'a pas eu besoin de finir : elle s'efface.
  await p.getByRole('button', { name: 'Supprimer cette analyse' }).click()
  await p.getByRole('button', { name: 'Supprimer', exact: true }).click()
  await p.waitForURL('**/analyses')
})

test('une erreur du site arrive au propriétaire, sans ce que le visiteur a écrit', async () => {
  const visiteur = await navigateur.newPage()
  await visiteur.goto(`${SITE}/demo`)
  await visiteur.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { polling: 50 })
  await Promise.all([
    visiteur.waitForResponse(r => r.url().endsWith('/browser-errors') && r.status() === 202),
    visiteur.evaluate(() => { setTimeout(() => { throw new TypeError('Panne sur « Awa Koné »') }) }),
  ])
  await visiteur.close()
  await p.goto(`${SITE}/messages`)
  await p.getByText('TypeError: Panne sur «…»').first().waitFor()
  await p.getByText(/1.fois sur \/demo/).waitFor()
  await p.getByRole('button', { name: /^Effacer l'erreur/ }).click()
  await p.getByText('Aucune erreur signalée.').waitFor()
  await p.goto(`${SITE}/analyses`)
})

test('les graphiques se manipulent au clavier, et l\'adresse garde la sélection', async () => {
  const q = await contexte.newPage()
  q.on('pageerror', e => erreurs.push(e.message))
  await q.emulateMedia({ reducedMotion: 'no-preference' }) // les animations ne doivent rien bloquer
  await q.goto(`${SITE}/demo?vue=tableau&m=m6`)
  const parametre = (nom: string, valeur: string | null) => q.waitForURL(u => u.searchParams.get(nom) === valeur)
  const croise = q.getByRole('group', { name: /^Croisement/ })
  await croise.focus()
  await q.keyboard.press('ArrowRight')
  await q.keyboard.press('Enter')
  await parametre('d2', '0')
  await parametre('d1', '0')
  await q.waitForTimeout(200)
  await q.keyboard.press('Enter') // une seconde fois : le filtre se retire
  await parametre('d2', null)
  await q.getByRole('group', { name: 'Forme du croisement' }).getByRole('button', { name: 'Surfaces' }).click()
  await q.getByRole('button', { name: /^Marge et Prix unitaire/ }).click()
  await parametre('l', 'm7.m5')
  await q.locator('#grains').getByText(/Force mesurée\s: 0,5/).waitFor()
  // Trois mesures en volume, orientées au clavier, puis retour au nuage à plat.
  const rangement = q.getByRole('group', { name: 'Rangement des grains' })
  await rangement.getByRole('button', { name: 'Volume' }).click()
  await q.getByLabel('Profondeur').waitFor()
  const dessus = q.getByRole('button', { name: 'De dessus' })
  await dessus.press('Enter')
  await q.locator('.vues [aria-pressed=true]', { hasText: 'De dessus' }).waitFor()
  await q.locator('#grains .zone').press('ArrowRight')
  await q.locator('#grains .bulle').waitFor()
  await rangement.getByRole('button', { name: 'Lien' }).click()
  await dessus.waitFor({ state: 'detached' })
  await q.locator('#grains').getByText(/Force mesurée\s: 0,5/).waitFor()
  // Une mesure négative ne se dessine pas en surfaces.
  await q.locator('.mesures').getByRole('button', { name: /^Marge/ }).click()
  await q.getByRole('group', { name: 'Forme du croisement' }).waitFor({ state: 'detached' })
  await q.locator('.filtres select').first().selectOption({ label: 'juillet 2025' })
  await parametre('p', '6.11')
  await q.locator('.mesures').getByText('+25\u00a0% sur la période d\'avant').waitFor()
  await q.getByRole('button', { name: 'Agrandir et comparer à la période précédente' }).click()
  await q.getByText('janvier 2025 à juin 2025').waitFor()
  await q.getByRole('button', { name: 'Passer au thème sombre' }).click()
  await q.getByRole('button', { name: 'Passer au thème clair' }).waitFor()
  await q.getByRole('button', { name: 'Qualité' }).click()
  const maille = q.getByRole('slider', { name: 'Passer la maille sur le fichier' })
  await maille.press('Home')
  assert.equal(await maille.getAttribute('aria-valuetext'), 'Fichier reçu')
  await maille.press('End')
  assert.equal(await maille.getAttribute('aria-valuetext'), 'Fichier nettoyé')
  await q.close()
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
  await p.getByRole('button', { name: 'J\'ai un mot de passe' }).click()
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

test('un fichier lâché sur la page ouvre le formulaire, déjà rempli', async () => {
  await p.getByRole('link', { name: 'Analyses', exact: true }).first().click()
  await p.getByRole('heading', { name: 'Vos analyses' }).waitFor()
  await p.getByRole('link', { name: 'Nouvelle analyse' }).waitFor()
  const lacher = (nom: string) => p.locator('.page').evaluate((page, nom) => {
    const dataTransfer = new DataTransfer()
    dataTransfer.items.add(new File(['a,b\n1,2\n'], nom))
    page.dispatchEvent(new DragEvent('drop', { dataTransfer, bubbles: true, cancelable: true }))
  }, nom)
  await lacher('photo.png')
  await lire('Format non accepté')
  await lacher('lache.csv')
  await p.waitForURL('**/analyses/nouvelle')
  await lire('lache.csv')
})

test('la liste garde l\'analyse, puis la supprime', async () => {
  await p.getByRole('link', { name: 'Analyses', exact: true }).first().click()
  await lire('Terminée')
  await lire('Un grain est une ligne de votre fichier')
  const ville = p.getByRole('button', { name: 'Ville', exact: true })
  await ville.click()
  assert.equal(await ville.getAttribute('aria-pressed'), 'true')
  await p.locator('.colonnes').getByText('Abidjan').first().waitFor({ state: 'attached' })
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

test('le choix des cookies est demandé une fois, respecté, et peut changer', async () => {
  const neuf = await navigateur.newContext({ viewport: { width: 1366, height: 768 }, reducedMotion: 'reduce' }), page = await neuf.newPage()
  await page.goto(`${SITE}/mentions-legales`)
  const question = page.getByRole('region', { name: 'Acceptez-vous les cookies ?' })
  await question.waitFor()
  assert.equal(await page.evaluate(() => localStorage.getItem('tamis-cookies')), null)
  // Les deux réponses ont la même taille.
  const [non, oui] = await Promise.all(['Refuser', 'Accepter'].map(name => question.getByRole('button', { name }).boundingBox()))
  assert.ok(Math.abs(non!.width - oui!.width) < 2 && non!.height === oui!.height)
  await question.getByRole('button', { name: 'Refuser' }).click()
  await question.waitFor({ state: 'detached' })
  await page.reload()
  await page.waitForTimeout(500)
  assert.equal(await question.count(), 0)
  assert.equal(await page.locator('script[src*="insights"]').count(), 0)
  await page.getByRole('button', { name: 'Cookies' }).click()
  await question.getByText('Votre choix actuel : refusé.').waitFor()
  await question.getByRole('button', { name: 'Accepter' }).click()
  assert.match((await page.evaluate(() => localStorage.getItem('tamis-cookies')))!, /"oui"/)
  await neuf.close()
})

test('l\'en-tête reste visible, et un bouton ramène en haut', async () => {
  const page = await contexte.newPage()
  await page.goto(`${SITE}/documentation`)
  await page.locator('p b', { hasText: /^Tamis$/ }).first().waitFor() // le nom du projet ressort dans les phrases
  const remonter = page.getByRole('button', { name: 'Revenir en haut' })
  assert.equal(await remonter.count(), 0)
  await page.mouse.move(600, 400)
  await page.mouse.wheel(0, 3000)
  await remonter.waitFor()
  assert.equal((await page.getByRole('banner').first().boundingBox())!.y, 0)
  await remonter.click()
  await page.waitForFunction(() => scrollY === 0)
  await remonter.waitFor({ state: 'detached' })
  await page.close()
})

test('à l\'accueil, le titre reste sous le menu et le bouton reste visible, même dans une fenêtre basse', async () => {
  const page = await contexte.newPage()
  for (const [width, height] of [[1265, 551], [1024, 500], [1366, 640], [1920, 950], [390, 780]] as const) {
    await page.setViewportSize({ width, height })
    await page.goto(SITE)
    const place = async (nom: string) => (await page.locator(nom).first().boundingBox())!
    const menu = await place('header'), titre = await place('h1'), bouton = await place('.scene .btn')
    assert.ok(titre.y >= menu.y + menu.height, `${width} × ${height} : titre sous le menu`)
    assert.ok(bouton.y + bouton.height <= height, `${width} × ${height} : bouton visible`)
  }
  await page.close()
})

test('l\'assistant répond aux questions fréquentes, et reste utile sans IA', async () => {
  const page = await contexte.newPage()
  await page.goto(`${SITE}/confidentialite`)
  const ouvrir = page.getByRole('button', { name: 'Aide', exact: true })
  await page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { polling: 50 })
  await ouvrir.click()
  const boite = page.getByRole('dialog', { name: 'Une question sur Tamis ?' })
  await boite.getByRole('button', { name: 'Est-ce gratuit ?' }).click()
  await boite.getByText('Rien n\'est vendu sur ce site.').waitFor()
  const champ = boite.getByLabel('Votre question')
  assert.equal(await boite.getByRole('button', { name: 'Envoyer la question' }).isDisabled(), true)
  await champ.fill('Puis-je envoyer un PDF ?')
  await page.keyboard.press('Enter')
  // Sans clé d'IA, les passages trouvés dans la documentation remplacent la réponse rédigée.
  await boite.getByText(/Réponse rédigée par une IA|dit de plus proche/).waitFor({ timeout: 30_000 })
  await boite.getByText(/ne peut pas envoyer de PDF/).first().waitFor({ state: 'attached' })
  // La conversation suit le visiteur d'une page à l'autre ; Échap rend la main au bouton.
  await boite.getByRole('link', { name: 'Lire les conditions' }).click()
  await page.waitForURL('**/conditions')
  await boite.getByText('Rien n\'est vendu sur ce site.').waitFor()
  await champ.focus()
  await page.keyboard.press('Escape')
  await boite.waitFor({ state: 'hidden' })
  assert.equal(await ouvrir.evaluate(b => b === document.activeElement), true)
  await page.close()
})
