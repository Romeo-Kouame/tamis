/* Un compte, de l'adresse e-mail à sa suppression. Le test tient la boîte d'envoi : aucun message ne sort.
   Mêmes variables que parcours.test.ts, qui doit être passé avant. Sans 3D, comme visiteur.test.ts. */
import assert from 'node:assert/strict'
import { createServer as serveurHttp, type Server as ServeurHttp } from 'node:http'
import { createServer, type Server } from 'node:net'
import { after, before, test } from 'node:test'
import { type Browser, chromium, type Page } from 'playwright-core'

const { SITE = 'http://localhost:3111', EMAIL = 'moi@exemple.test', MOT_DE_PASSE = 'mot-de-passe-test' } = process.env
const AWA = 'awa@exemple.test', KOFFI = 'koffi@gmail.com', MANGUE = 'une mangue bien mûre', PAPAYE = 'une papaye bien mûre'
let navigateur: Browser, page: Page, boite: Server, google: ServeurHttp
const erreurs: string[] = [], messages: string[] = []

/* Le strict nécessaire du protocole SMTP. */
const tenirBoite = () => createServer((prise) => {
  let texte = '', corps = false
  prise.write('220 essai\r\n')
  prise.on('error', () => {})
  prise.on('data', (d) => {
    texte += d.toString()
    if (corps) {
      if (!texte.endsWith('\r\n.\r\n')) return
      messages.push(texte)
      corps = false
      texte = ''
      return void prise.write('250 recu\r\n')
    }
    for (let fin = texte.indexOf('\r\n'); fin >= 0 && !corps; fin = texte.indexOf('\r\n')) {
      const ordre = texte.slice(0, fin).toUpperCase()
      texte = texte.slice(fin + 2)
      if (ordre.startsWith('EHLO')) prise.write('250-essai\r\n250 AUTH PLAIN\r\n')
      else if (ordre.startsWith('AUTH')) prise.write('235 ok\r\n')
      else if (ordre === 'DATA') {
        corps = true
        prise.write('354 ok\r\n')
      }
      else if (ordre === 'QUIT') prise.end('221 fin\r\n')
      else prise.write('250 ok\r\n')
    }
  })
})
/* Google, réduit à ses deux adresses : le choix du compte, puis le jeton. */
let compteGoogle = KOFFI, refuse = false
function tenirGoogle() {
  let nonce: string | null
  return serveurHttp((demande, reponse) => {
    const { pathname, searchParams: q } = new URL(demande.url!, 'http://google')
    if (pathname === '/choix') {
      nonce = q.get('nonce')
      assert.equal(q.get('scope'), 'openid email')
      const suite = new URLSearchParams({ state: q.get('state')!, ...(refuse ? { error: 'access_denied' } : { code: 'un-code' }) })
      return void reponse.writeHead(302, { location: `${q.get('redirect_uri')}?${suite}` }).end()
    }
    const dit = { iss: 'https://accounts.google.com', aud: 'tamis-essai', exp: Date.now() / 1000 + 60, nonce, email: compteGoogle, email_verified: true }
    reponse.setHeader('Content-Type', 'application/json')
    reponse.end(JSON.stringify({ id_token: `e30.${Buffer.from(JSON.stringify(dit)).toString('base64url')}.x` }))
  })
}
/* Un appareil avec lecteur d'empreinte, qui reconnaît toujours son propriétaire. */
async function donnerLecteur(p: Page) {
  const cdp = await p.context().newCDPSession(p)
  await cdp.send('WebAuthn.enable')
  await cdp.send('WebAuthn.addVirtualAuthenticator', { options: { protocol: 'ctap2', transport: 'internal', hasResidentKey: true, hasUserVerification: true, isUserVerified: true, automaticPresenceSimulation: true } })
}
/** Le code du dernier message, une fois arrivé. */
async function dernierCode(rang: number) {
  for (let i = 0; i < 100 && messages.length < rang; i++) await new Promise(r => setTimeout(r, 100))
  assert.equal(messages.length, rang)
  return /^Subject: (\d{6}) est votre code Tamis/m.exec(messages.at(-1)!)![1]!
}
async function onglet() {
  const contexte = await navigateur.newContext({ viewport: { width: 1366, height: 768 }, reducedMotion: 'reduce', locale: 'fr-FR' })
  await contexte.addInitScript(() => localStorage.setItem('tamis-cookies', JSON.stringify({ choix: 'non', le: Date.now() })))
  await contexte.addInitScript(() => localStorage.setItem('tamis-visite', '1'))
  const p = await contexte.newPage()
  p.on('pageerror', e => erreurs.push(e.message))
  return p
}
before(async () => {
  boite = tenirBoite().listen(2525, '127.0.0.1')
  google = tenirGoogle().listen(2526, '127.0.0.1')
  navigateur = await chromium.launch({ channel: 'chrome', args: ['--disable-3d-apis'] })
  page = await onglet()
  await donnerLecteur(page)
})
after(async () => {
  await navigateur?.close()
  boite?.close()
  google?.close()
})
const mot = (p: Page, nom = 'Mot de passe') => p.getByLabel(nom, { exact: true })
const tient = () => page.evaluate(() => document.documentElement.scrollHeight - innerHeight)
const menu = (p: Page) => p.getByRole('navigation', { name: 'Menu principal' })

test('un code reçu par e-mail ouvre un compte, une fois les règles acceptées', async () => {
  await page.goto(`${SITE}/connexion?suite=/analyses/nouvelle`)
  await page.getByRole('button', { name: 'Créer un compte' }).click()
  await page.getByLabel('Email').fill(AWA)
  await page.getByRole('button', { name: 'Recevoir mon code' }).click()
  await page.getByRole('heading', { name: 'Regardez vos e-mails' }).waitFor()
  assert.equal(await tient(), 0)
  const code = await dernierCode(1)
  assert.match(messages[0]!, /^To: .*awa@exemple\.test/m)
  // Le navigateur ne connaît pas le code : il n'est que dans l'e-mail.
  assert.ok(!(await page.content()).includes(code))
  await page.getByLabel('Code').fill(code === '000000' ? '000001' : '000000')
  await page.getByRole('button', { name: 'Continuer', exact: true }).click()
  await page.getByText('Code faux ou expiré.').waitFor()
  await page.getByLabel('Code').fill(`${code.slice(0, 3)} ${code.slice(3)}`)
  await page.keyboard.press('Enter')
  await page.getByRole('heading', { name: 'Une dernière chose' }).waitFor()
  assert.equal(await tient(), 0)
  await mot(page).fill(MANGUE)
  // Sans accord, rien ne se crée.
  await page.getByRole('button', { name: 'Créer mon compte' }).click()
  assert.equal(new URL(page.url()).pathname, '/connexion')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Créer mon compte' }).click()
  await page.waitForURL(u => u.pathname === '/analyses/nouvelle')
  await page.getByText('Il vous reste 5\u00a0analyses aujourd\'hui.').waitFor()
  const cookie = (await page.context().cookies()).find(c => c.name === 'tamis_session')!
  assert.ok(cookie.httpOnly && cookie.sameSite === 'Strict')
  // On reste connecté 90 jours, et l'accueil le sait.
  assert.ok(Math.abs(cookie.expires - Date.now() / 1000 - 90 * 86400) < 600)
  await page.goto(SITE)
  await page.getByRole('button', { name: 'Votre compte' }).waitFor()
  await page.goto(`${SITE}/analyses/nouvelle`)
})

test('un compte analyse son fichier et suit ce qui lui reste', async () => {
  const lignes = Array.from({ length: 60 }, (_, i) => `2025-01-${String(i % 28 + 1).padStart(2, '0')};${['Riz', 'Café'][i % 2]};${100 + i * 7}`)
  await page.locator('input[type=file]').setInputFiles({ name: 'awa.csv', mimeType: 'text/csv', buffer: Buffer.from(`Date;Produit;Montant\n${lignes.join('\n')}\n`) })
  await page.getByRole('radio', { name: /^Automatique/ }).check()
  await page.getByRole('checkbox', { name: /^Explications par IA/ }).uncheck()
  await page.getByRole('button', { name: 'Lancer l\'analyse' }).click()
  await page.getByRole('navigation', { name: 'Parties du résultat' }).waitFor({ timeout: 90_000 })
  // Le menu du compte est tout à droite ; Échap le ferme et rend la main à son bouton.
  const mien = page.getByRole('button', { name: 'Votre compte' }), panneau = page.locator('#menu-compte')
  await mien.click()
  await panneau.getByText(AWA).waitFor()
  await page.keyboard.press('Escape')
  await panneau.waitFor({ state: 'hidden' })
  assert.equal(await mien.evaluate(b => b === document.activeElement), true)
  await mien.click()
  await panneau.getByRole('link', { name: 'Mon compte' }).click()
  await page.locator('main').getByText('Il vous reste 4\u00a0analyses aujourd\'hui').waitFor()
  await page.locator('main').getByText(AWA).waitFor()
})

test('la visite guidée se relance depuis Mon compte et se passe au clavier', async () => {
  await page.locator('main').getByRole('link', { name: /^Visite guidée/ }).click()
  const visite = page.locator('dialog.visite')
  await visite.getByRole('heading', { name: 'Lancez une analyse ici' }).waitFor()
  await page.keyboard.press('Enter')
  await visite.getByRole('heading', { name: 'Votre compte est ici' }).waitFor()
  await page.keyboard.press('Escape')
  await visite.waitFor({ state: 'hidden' })
  assert.equal(new URL(page.url()).search, '')
})

test('un exemple, puis un tableau collé, remplissent le formulaire', async () => {
  await page.goto(`${SITE}/analyses/nouvelle?exemple=notes`)
  await page.getByText('exemple-notes.csv').waitFor()
  assert.match(await page.getByRole('textbox', { name: 'Votre question' }).inputValue(), /^Dans quelle matière/)
  await page.getByRole('heading', { name: 'Votre fichier a l\'air prêt' }).waitFor()
  await page.getByRole('button', { name: 'Coller un tableau' }).click()
  await page.getByLabel('Vos cellules').fill('Ville\t\tVente\nMan\t3\t1200\nGôh\t4\t900')
  await page.getByRole('button', { name: 'Utiliser ce tableau' }).click()
  await page.getByText('tableau-colle.csv').waitFor()
  await page.getByText('Une colonne sans titre').waitFor()
  await page.getByRole('button', { name: 'Lien Google Sheets' }).click()
  await page.getByLabel('Lien de partage').fill('https://exemple.org/feuille')
  await page.getByRole('button', { name: 'Lire la feuille' }).click()
  await page.getByText('Collez le lien de partage').waitFor()
  await page.getByRole('button', { name: 'Annuler' }).click()
})

test('les pages du propriétaire restent fermées à un compte', async () => {
  for (const nom of ['Comptes', 'Clés API', 'Messages']) assert.equal(await menu(page).getByRole('link', { name: nom }).count(), 0)
  for (const chemin of ['/comptes', '/cles', '/messages']) {
    await page.goto(SITE + chemin)
    await page.waitForURL('**/analyses')
  }
  assert.equal(await page.evaluate(() => fetch('/api/v1/accounts').then(r => r.status)), 403)
})

test('le propriétaire change le nombre d\'analyses, et la personne est prévenue deux fois', async () => {
  const chef = await onglet()
  await chef.goto(`${SITE}/connexion?suite=/comptes`)
  await chef.getByLabel('Email').fill(EMAIL)
  await mot(chef).fill(MOT_DE_PASSE)
  await chef.keyboard.press('Enter')
  await chef.getByRole('heading', { name: AWA }).waitFor()
  await chef.getByText('1 sur 5 aujourd\'hui').waitFor()
  const changer = async (n: string) => {
    await chef.getByRole('button', { name: `Changer le nombre d'analyses de ${AWA}` }).click()
    await chef.getByLabel(/^Nombre d'analyses/).fill(n)
    await chef.getByRole('button', { name: 'Enregistrer et prévenir' }).click()
    await chef.getByText(`${AWA} a maintenant ${n}\u00a0analyses par jour.`).waitFor()
  }
  await changer('12')
  await chef.getByText('dans son espace et dans sa boîte mail').waitFor()
  await chef.getByText('1 sur 12 aujourd\'hui').waitFor()
  assert.equal(messages.length, 2)
  assert.match(messages[1]!, /^To: .*awa@exemple\.test/m)
  assert.match(messages[1]!, /compte#preferences/)
  await page.goto(`${SITE}/analyses`)
  await page.getByRole('button', { name: 'Vos avis, 1 nouveau' }).click()
  await page.getByText('Vous avez maintenant 12\u00a0analyses par jour. Avant, c\'était 5.').waitFor()
  // Elle ne veut plus d'e-mail : l'avis suivant reste dans son espace.
  await page.goto(`${SITE}/compte`)
  await page.getByRole('button', { name: 'Vos avis', exact: true }).waitFor()
  await page.locator('main').getByText('Il vous reste 11\u00a0analyses aujourd\'hui').waitFor()
  const accord = page.getByRole('checkbox', { name: /^Avis par e-mail/ }), garde = page.waitForResponse(r => r.url().endsWith('/notices/mail'))
  await accord.uncheck()
  assert.equal((await garde).status(), 204)
  await changer('5')
  await chef.getByText('a choisi de ne pas en recevoir').waitFor()
  assert.equal(messages.length, 2)
  await chef.context().close()
})

test('le propriétaire bloque le compte, puis le débloque', async () => {
  const chef = await onglet()
  await chef.goto(`${SITE}/connexion?suite=/comptes`)
  await chef.getByLabel('Email').fill(EMAIL)
  await mot(chef).fill(MOT_DE_PASSE)
  await chef.keyboard.press('Enter')
  await chef.getByRole('button', { name: `Bloquer ${AWA}` }).click()
  await chef.getByText('Bloqué', { exact: true }).waitFor()
  await page.goto(`${SITE}/compte`)
  await page.waitForURL('**/connexion?suite=/compte')
  await chef.getByRole('button', { name: `Débloquer ${AWA}` }).click()
  await chef.getByText('Bloqué', { exact: true }).waitFor({ state: 'detached' })
  await chef.context().close()
})

test('au retour, l\'adresse est déjà écrite : il ne manque que le mot de passe', async () => {
  assert.equal(await page.getByLabel('Email').inputValue(), AWA)
  assert.equal(await mot(page).evaluate(c => c === document.activeElement), true)
  assert.equal(await tient(), 0)
  await page.keyboard.type('un mauvais mot de passe')
  await page.keyboard.press('Enter')
  await page.getByText('Adresse ou mot de passe incorrect.').waitFor()
  assert.equal(await tient(), 0)
  assert.equal(await page.getByLabel('Email').inputValue(), AWA)
  await mot(page).fill(MANGUE)
  await page.keyboard.press('Enter')
  await page.waitForURL(u => u.pathname === '/compte')
  assert.equal(messages.length, 2)
})

test('on change son mot de passe, et une clé d\'accès le remplace', async () => {
  await page.getByRole('button', { name: 'Changer mon mot de passe' }).click()
  await mot(page, 'Mot de passe actuel').fill('ce n\'est pas lui')
  await mot(page, 'Nouveau mot de passe').fill(PAPAYE)
  await page.getByRole('button', { name: 'Enregistrer', exact: true }).click()
  await page.getByText('Le mot de passe actuel est incorrect.').waitFor()
  await mot(page, 'Mot de passe actuel').fill(MANGUE)
  await page.getByRole('button', { name: 'Enregistrer', exact: true }).click()
  await page.getByText('Mot de passe changé.').waitFor()
  await page.getByRole('button', { name: 'Ajouter une clé' }).click()
  await page.getByRole('button', { name: /^Retirer la clé/ }).waitFor()
  await page.getByRole('button', { name: 'Fermer ma session' }).click()
  await page.waitForURL(u => u.pathname === '/')
  await page.goto(`${SITE}/connexion?suite=/compte`)
  await page.getByRole('button', { name: 'Clé d\'accès' }).click()
  await page.waitForURL(u => u.pathname === '/compte')
  await page.getByRole('button', { name: /^Retirer la clé/ }).click()
  await page.getByText('Clé retirée').waitFor()
  await page.getByRole('button', { name: 'Fermer ma session' }).click()
  await page.waitForURL(u => u.pathname === '/')
})

test('Google ouvre un compte, et une adresse qu\'il ne gère pas passe par un code', async () => {
  const p = await onglet()
  refuse = true
  await p.goto(`${SITE}/connexion?suite=/suivi`)
  await p.getByRole('link', { name: 'Continuer avec Google' }).click()
  await p.getByText('Vous avez quitté Google avant la fin.').waitFor()
  refuse = false
  await p.getByRole('link', { name: 'Continuer avec Google' }).click()
  await p.getByRole('heading', { name: 'Une dernière chose' }).waitFor()
  await p.getByRole('checkbox').check()
  await p.getByRole('button', { name: 'Créer mon compte' }).click()
  await p.waitForURL(u => u.pathname === '/suivi')
  await p.goto(`${SITE}/compte`)
  await p.locator('main').getByText(KOFFI).waitFor()
  // Un retour que ce navigateur n'a pas demandé n'ouvre rien.
  await p.goto(`${SITE}/api/google/retour?code=x&state=y`)
  await p.waitForURL(u => u.pathname !== '/api/google/retour')
  await p.context().close()
  const q = await onglet()
  compteGoogle = 'koffi@yahoo.test'
  await q.goto(`${SITE}/connexion`)
  await q.getByRole('link', { name: 'Continuer avec Google' }).click()
  await q.getByText('Google ne gère pas lui-même cette adresse.').waitFor()
  assert.equal(await q.getByLabel('Email').inputValue(), compteGoogle)
  assert.ok(!q.url().includes('koffi'))
  // L'adresse vérifiée vient de la session chiffrée : le navigateur ne peut pas en donner une autre.
  assert.equal(await q.evaluate(email => fetch('/api/v1/google', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, consent: true }) }).then(r => r.status), AWA), 400)
  await q.context().close()
})

test('un mot de passe oublié se remplace par e-mail, puis on supprime son compte', async () => {
  await page.goto(`${SITE}/connexion?suite=/compte`)
  await page.getByRole('button', { name: 'Mot de passe oublié' }).click()
  assert.equal(await page.getByLabel('Email').inputValue(), AWA)
  await page.getByRole('button', { name: 'Recevoir mon code' }).click()
  assert.equal(await page.getByRole('button', { name: /^Renvoyer le code dans \d+/ }).isDisabled(), true)
  await dernierCode(3)
  const lien = /http:\/\/localhost:3111\/connexion#\S+/.exec(messages[2]!.replace(/=\r\n/g, '').replace(/=3D/g, '='))![0]
  // Ouvert ailleurs, sur un appareil partagé : l'adresse est montrée avant d'entrer, et n'est pas retenue.
  const autre = await onglet()
  await autre.goto(lien)
  await autre.locator('form').getByText(AWA).waitFor()
  assert.equal(new URL(autre.url()).hash, '')
  await autre.getByRole('checkbox', { name: 'Rester connecté' }).uncheck()
  await autre.getByRole('button', { name: 'Ouvrir mon espace' }).click()
  await autre.getByRole('heading', { name: 'Votre mot de passe' }).waitFor()
  await mot(autre).fill(MANGUE)
  await autre.keyboard.press('Enter')
  await autre.waitForURL(u => u.pathname === '/analyses')
  assert.equal((await autre.context().cookies()).find(c => c.name === 'tamis_session')!.expires, -1)
  assert.equal(await autre.evaluate(() => localStorage.getItem('tamis-connu')), null)
  await page.goto(`${SITE}/connexion?suite=/compte`)
  await mot(page).fill(MANGUE)
  await page.keyboard.press('Enter')
  await page.waitForURL(u => u.pathname === '/compte')
  await page.getByRole('button', { name: 'Déconnecter' }).click()
  await page.getByText('Vos autres appareils sont déconnectés.').waitFor()
  await autre.goto(`${SITE}/analyses`)
  await autre.waitForURL(u => u.pathname === '/connexion')
  await autre.context().close()
  // La zone dangereuse est la dernière de la page, et demande de recopier un mot.
  assert.equal(await page.locator('main section').last().getByRole('heading').textContent(), 'Zone dangereuse')
  await page.getByRole('button', { name: 'Supprimer mon compte' }).click()
  const oui = page.getByRole('button', { name: 'Supprimer', exact: true })
  assert.equal(await oui.isDisabled(), true)
  await page.getByLabel(/^Pour confirmer/).fill('supprimer')
  await oui.click()
  await page.waitForURL(u => u.pathname === '/')
  assert.equal(await page.evaluate(() => localStorage.getItem('tamis-connu')), null)
  assert.equal(await page.evaluate(() => fetch('/api/v1/me').then(r => r.status)), 401)
  assert.deepEqual(erreurs, [])
})
