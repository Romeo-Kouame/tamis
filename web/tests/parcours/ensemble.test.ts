/* Travailler à plusieurs, être prévenu, se protéger : partage commenté, e-mails, annonces, double vérification, application.
   Mêmes variables que parcours.test.ts, qui doit être passé avant. La boîte d'envoi est fausse. */
import assert from 'node:assert/strict'
import { createHmac } from 'node:crypto'
import type { Server } from 'node:net'
import { after, before, test } from 'node:test'
import { type Browser, type BrowserContextOptions, chromium, type Page } from 'playwright-core'
import { lireMessage, tenirBoite } from './boite.ts'

const { SITE = 'http://localhost:3111', EMAIL = 'moi@exemple.test', MOT_DE_PASSE = 'mot-de-passe-test', CAPTURES } = process.env
const LECTRICE = 'fatou@exemple.test'
let navigateur: Browser, p: Page, boite: Server, analyse = '', lien = ''
const erreurs: string[] = [], messages: string[] = []

async function onglet(options: BrowserContextOptions = {}) {
  const contexte = await navigateur.newContext({ viewport: { width: 1280, height: 640 }, colorScheme: 'light', reducedMotion: 'reduce', locale: 'fr-FR', ...options })
  await contexte.addInitScript(() => localStorage.setItem('tamis-cookies', JSON.stringify({ choix: 'non', le: Date.now() })))
  await contexte.addInitScript(() => localStorage.setItem('tamis-visite', '1'))
  const page = await contexte.newPage()
  page.on('pageerror', e => erreurs.push(e.message))
  return page
}
const garder = async (nom: string, page = p) => {
  if (!CAPTURES) return
  await page.waitForTimeout(400)
  await page.screenshot({ path: `${CAPTURES}/${nom}.png` })
}
/** Nuxt a pris la main : les boutons répondent. */
const pret = (page: Page) => page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__)
async function recu(rang: number) {
  for (let i = 0; i < 150 && messages.length < rang; i++) await new Promise(r => setTimeout(r, 100))
  assert.equal(messages.length, rang)
  return lireMessage(messages.at(-1)!)
}
async function entrer(page: Page, suite: string) {
  await page.goto(`${SITE}/connexion?suite=${suite}`)
  await page.getByLabel('Email').fill(EMAIL)
  await page.getByLabel('Mot de passe', { exact: true }).fill(MOT_DE_PASSE)
  await page.keyboard.press('Enter')
}
/** Le code qu'afficherait l'application du téléphone (RFC 6238). « avance » : le suivant, car un code ne sert qu'une fois. */
function codeDuTelephone(secret: string, avance = 0) {
  const bits = [...secret].map(c => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c).toString(2).padStart(5, '0')).join('')
  const cle = Buffer.from(bits.match(/.{8}/g)!.map(o => Number.parseInt(o, 2))), compteur = Buffer.alloc(8)
  compteur.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000) + avance))
  const h = createHmac('sha1', cle).update(compteur).digest()
  return String((h.readUInt32BE(h[19]! & 15) & 0x7FFFFFFF) % 1e6).padStart(6, '0')
}
before(async () => {
  boite = tenirBoite(messages)
  navigateur = await chromium.launch({ channel: 'chrome', args: ['--disable-3d-apis'] })
  p = await onglet()
})
after(async () => {
  await navigateur?.close()
  boite?.close()
})

test('on demande à être prévenu, et l\'e-mail part quand l\'analyse est prête', async () => {
  await entrer(p, '/analyses/nouvelle')
  const lignes = Array.from({ length: 80 }, (_, i) => `2025-0${i % 6 + 1}-${String(i % 28 + 1).padStart(2, '0')};${['Riz', 'Café', 'Savon'][i % 3]};${100 + i * 7};${i % 3 === 2 ? 900 + i * 7 : 40}`)
  await p.locator('input[type=file]').setInputFiles({ name: 'boutique.csv', mimeType: 'text/csv', buffer: Buffer.from(`Date;Produit;Montant;Cout\n${lignes.join('\n')}\n`) })
  await p.getByRole('textbox', { name: 'Votre question' }).fill('Quels produits dois-je arrêter ?')
  await p.getByRole('radio', { name: /^Je valide/ }).check()
  await p.getByRole('checkbox', { name: /^Explications par IA/ }).uncheck()
  await p.getByRole('button', { name: 'Lancer l\'analyse' }).click()
  // L'analyse attend une réponse : le choix se fait tranquillement.
  await p.waitForURL(/analyses\/[0-9a-f-]{36}$/, { timeout: 60_000 })
  analyse = new URL(p.url()).pathname.split('/').pop()!
  await p.getByRole('button', { name: 'Continuer' }).waitFor({ timeout: 60_000 })
  const accord = await p.evaluate(() => fetch('/api/v1/notices/mail', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"jobs":true}' }).then(r => r.status))
  assert.equal(accord, 204)
  await p.getByRole('button', { name: 'Continuer' }).click()
  await p.getByRole('switch', { name: 'Vous serez prévenu par e-mail' }).waitFor()
  await garder('prevenir')
  await p.getByRole('button', { name: 'Analyser', exact: true }).click({ timeout: 60_000 })
  await p.getByRole('navigation', { name: 'Parties du résultat' }).waitFor({ timeout: 90_000 })
  const texte = await recu(1)
  assert.match(texte, new RegExp(`/analyses/${analyse}`))
  // Le nom du fichier est une donnée : il ne voyage pas.
  assert.ok(!texte.includes('boutique'))
})

test('un partage commenté : on écrit sans compte, on répond, on efface', async () => {
  await p.getByRole('button', { name: 'Partager', exact: true }).click()
  await p.getByRole('checkbox', { name: /^Autoriser les commentaires/ }).check()
  await garder('partage-commentaires')
  await p.getByRole('button', { name: 'Créer le lien' }).click()
  lien = await p.locator('.secret code').innerText()
  await p.getByRole('button', { name: 'Fermer', exact: true }).click()
  const amie = await onglet()
  await amie.goto(lien)
  await amie.getByLabel('Votre nom').fill('Fatou')
  await amie.getByLabel('Votre commentaire').fill('Le savon se vend mal chez moi aussi.\n<b>Et le café ?</b>')
  await amie.getByRole('button', { name: 'Publier' }).click()
  await amie.getByText('Merci, votre commentaire est publié.').waitFor()
  await garder('commentaires', amie)
  await p.goto(`${SITE}/analyses`)
  await p.getByRole('button', { name: 'Vos avis, 1 nouveau' }).click()
  await garder('cloche')
  await p.getByRole('link', { name: 'Lire le commentaire' }).click()
  const zone = p.locator('#commentaires')
  // Le texte reste du texte.
  await zone.getByText('<b>Et le café ?</b>').waitFor()
  await zone.getByLabel('Votre réponse').fill('Il marche bien.')
  await zone.getByRole('button', { name: 'Répondre' }).click()
  await zone.getByText('Votre réponse est publiée.').waitFor()
  await garder('reponse')
  await amie.reload()
  await amie.getByText('Il marche bien.').waitFor()
  await zone.getByRole('button', { name: /^Effacer le commentaire de Fatou/ }).click()
  await zone.getByText('Commentaire effacé.').waitFor()
  assert.equal(await zone.getByRole('listitem').count(), 1)
  await amie.context().close()
})

test('l\'essentiel tient dans une image', async () => {
  await p.getByRole('button', { name: /^Image/ }).click()
  const image = p.getByRole('img', { name: /^Résumé : Quels produits/ })
  await image.waitFor()
  assert.deepEqual(await image.evaluate(async (i: HTMLImageElement) => (await i.decode(), [i.naturalWidth, i.naturalHeight])), [1080, 1350])
  await garder('image')
  const [fichier] = await Promise.all([p.waitForEvent('download'), p.getByRole('link', { name: 'Enregistrer' }).click()])
  assert.equal(fichier.suggestedFilename(), 'tamis-resume.png')
  if (CAPTURES) await fichier.saveAs(`${CAPTURES}/tamis-resume.png`)
  await p.getByRole('button', { name: 'Fermer', exact: true }).click()
})

test('au doigt, on glisse d\'une partie à l\'autre', async () => {
  const tel = await onglet({ viewport: { width: 390, height: 760 }, hasTouch: true, isMobile: true })
  await tel.goto(lien)
  const partie = () => tel.getByRole('navigation', { name: 'Parties du résultat' }).locator('[aria-current]').innerText()
  const repere = tel.getByText('Glissez vers la gauche')
  await repere.waitFor()
  // L'aide s'efface après le premier geste : on se repère sur la barre des parties.
  const amener = () => tel.getByRole('navigation', { name: 'Parties du résultat' }).evaluate(r => scrollTo(0, r.getBoundingClientRect().top + scrollY - 150))
  await amener()
  const depart = await partie(), cdp = await tel.context().newCDPSession(tel)
  const glisser = async (de: number, a: number, y = 420) => {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: de, y }] })
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: a, y: y + 4 }] })
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    await tel.waitForTimeout(700)
  }
  await garder('glisser', tel)
  await glisser(300, 90)
  const suite = await partie()
  assert.notEqual(suite, depart)
  await amener()
  await glisser(90, 300)
  assert.equal(await partie(), depart)
  await tel.context().close()
})

test('une feuille se planifie, se met en pause et s\'efface', async () => {
  // La vraie lecture d'une feuille appartient aux tests de l'API : ici, aucun appel ne part vers Google.
  const feuille = { id: 'b1', name: 'Ventes', objective: 'Quoi arrêter ?', ai: false, weekday: 1, next_run: '2027-01-04', last_error: null, paused: null as string | null, created_at: '2026-12-28T10:00:00Z', last_job: null, last_run: null }
  await p.route('**/api/v1/schedules**', (r) => {
    if (r.request().method() === 'GET') return r.fulfill({ json: [] })
    if (r.request().method() === 'DELETE') return r.fulfill({ status: 204 })
    if (r.request().url().endsWith('/pause')) return r.fulfill({ json: { ...feuille, paused: 'asked' } })
    return r.fulfill({ status: 201, json: feuille })
  })
  await p.goto(`${SITE}/analyses#planifiees`)
  await p.getByRole('button', { name: 'Planifier une analyse' }).click()
  await p.getByLabel('Lien de la feuille Google').fill('https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit')
  await p.getByLabel('Son nom ici').fill('Ventes')
  await garder('planifier')
  await p.getByRole('checkbox', { name: /^J'accepte que Tamis garde ce lien/ }).check()
  await p.getByRole('button', { name: 'Planifier', exact: true }).click()
  await p.getByRole('heading', { name: 'Ventes' }).waitFor()
  await garder('planifiee')
  await p.getByRole('button', { name: 'Mettre en pause : Ventes' }).click()
  await p.getByRole('button', { name: 'Reprendre : Ventes' }).waitFor()
  await p.getByRole('button', { name: 'Supprimer la planification Ventes' }).click()
  await p.getByRole('button', { name: 'Supprimer', exact: true }).click()
  await p.getByRole('heading', { name: 'Ventes' }).waitFor({ state: 'detached' })
  await p.unroute('**/api/v1/schedules**')
})

test('une annonce part aux personnes inscrites, avec le moyen de se désinscrire', async () => {
  const lectrice = await onglet()
  await lectrice.goto(SITE)
  await pret(lectrice)
  await lectrice.getByLabel('Votre e-mail, pour les nouvelles').fill(LECTRICE)
  await lectrice.getByRole('form', { name: 'Recevoir les nouvelles' }).getByRole('checkbox').check()
  await lectrice.getByRole('button', { name: 'M\'inscrire' }).click()
  await lectrice.getByText('Merci, c\'est noté.').waitFor()
  await p.goto(`${SITE}/messages`)
  await p.getByLabel('Titre de l\'e-mail').fill('Tamis parle anglais')
  await p.getByPlaceholder('Bonjour,').fill('Bonjour,\n\nLe site se lit en anglais : https://tamis-mocha.vercel.app/en')
  await garder('annonce')
  const avant = messages.length
  await p.getByRole('button', { name: 'M\'envoyer un essai' }).click()
  await p.getByText('L\'essai est parti vers votre adresse.').waitFor()
  assert.match(await recu(avant + 1), new RegExp(`^To: .*${EMAIL}`, 'm'))
  await p.getByRole('button', { name: /^Envoyer à/ }).click()
  await p.getByRole('dialog').getByRole('button', { name: 'Envoyer', exact: true }).click()
  await p.getByText(/e-mails? partis?\./).waitFor({ timeout: 30_000 })
  const texte = messages.map(lireMessage).find(m => m.includes(`To: ${LECTRICE}`))!
  assert.match(texte, /^List-Unsubscribe: </m)
  await lectrice.goto(`${SITE}/desinscription#email=${LECTRICE}`)
  await lectrice.waitForFunction(a => [...document.querySelectorAll<HTMLInputElement>('main input')].some(i => i.value === a), LECTRICE)
  assert.equal(new URL(lectrice.url()).hash, '')
  await lectrice.getByRole('button', { name: 'Me désinscrire' }).click()
  await lectrice.getByRole('heading', { name: 'C\'est fait' }).waitFor()
  await lectrice.context().close()
})

test('la double vérification ferme l\'espace à qui n\'a que le mot de passe', async () => {
  await p.goto(`${SITE}/compte`)
  await p.getByRole('button', { name: 'Activer la double vérification' }).click()
  await p.getByLabel('Votre mot de passe', { exact: true }).fill(MOT_DE_PASSE)
  await p.getByRole('button', { name: 'Continuer' }).click()
  await p.getByRole('img', { name: 'Code à scanner avec l\'application de codes' }).waitFor()
  await garder('double-scan')
  const secret = (await p.locator('.secret code').innerText()).replace(/\s/g, '')
  await p.getByLabel('Les 6 chiffres affichés par l\'application').fill(codeDuTelephone(secret))
  await p.getByRole('button', { name: 'Vérifier et activer' }).click()
  await p.getByRole('heading', { name: 'Gardez ces codes de secours' }).waitFor()
  await garder('double-secours')
  const [secours] = await p.locator('.codes code').allInnerTexts()
  await p.getByRole('checkbox', { name: /^Je les ai gardés/ }).check()
  await p.getByRole('button', { name: 'J\'ai terminé' }).click()
  await p.getByText('La double vérification est active.').waitFor()
  const voleur = await onglet()
  await entrer(voleur, '/compte')
  await voleur.getByRole('heading', { name: 'Le code de votre téléphone' }).waitFor()
  assert.equal(await voleur.evaluate(() => fetch('/api/v1/me').then(r => r.status)), 401)
  await voleur.getByLabel('Code').fill('000000')
  await voleur.keyboard.press('Enter')
  await voleur.getByRole('alert').waitFor()
  await garder('double-code', voleur)
  await voleur.getByLabel('Code').fill(secours!)
  await voleur.keyboard.press('Enter')
  await voleur.waitForURL(u => u.pathname === '/compte')
  await voleur.context().close()
  await p.getByRole('button', { name: 'Arrêter la double vérification' }).click()
  const fenetre = p.getByRole('dialog')
  await fenetre.getByLabel('Votre mot de passe', { exact: true }).fill(MOT_DE_PASSE)
  await fenetre.getByLabel(/^Code du téléphone/).fill(codeDuTelephone(secret, 1))
  await fenetre.getByRole('button', { name: 'Arrêter' }).click()
  await p.getByText('La double vérification est arrêtée.').waitFor()
})

test('l\'état du service se lit sans compte', async () => {
  const page = await onglet()
  await page.goto(`${SITE}/etat`)
  await page.getByText('Tout fonctionne.').waitFor({ timeout: 40_000 })
  assert.equal(await page.locator('.reglage').filter({ hasText: 'En service' }).count() >= 4, true)
  // Aucun chiffre n'est inventé tant qu'aucun contrôle n'a eu lieu.
  await page.getByText('Aucun contrôle n\'est encore enregistré.').waitFor()
  await garder('etat', page)
  await page.context().close()
})

test('le site se lit en anglais, message envoyé compris', async () => {
  const page = await onglet({ locale: 'en-GB' })
  await page.goto(`${SITE}/etude-de-cas`)
  await pret(page)
  await page.getByRole('link', { name: 'EN', exact: true }).click()
  await page.getByRole('heading', { level: 1, name: 'The soap that cost a million' }).waitFor()
  assert.equal(await page.locator('html').getAttribute('lang'), 'en')
  await page.getByRole('navigation', { name: 'Main menu' }).getByRole('link', { name: 'Contact' }).click()
  await page.waitForURL('**/en/contact')
  await page.getByLabel('Your name', { exact: true }).fill('Ada')
  await page.getByLabel('Your email', { exact: true }).fill(LECTRICE)
  await page.getByLabel(/^Your message/).fill('Can I use it with my own spreadsheets?')
  await page.getByRole('checkbox', { name: /^I agree that my name/ }).check()
  // Le formulaire laisse passer une personne, pas un programme : elle met plus de trois secondes à écrire.
  await page.waitForTimeout(3200)
  await page.getByRole('button', { name: 'Send the message' }).click()
  await page.getByRole('heading', { name: 'Thank you, your message has arrived' }).waitFor()
  await page.getByRole('link', { name: 'FR', exact: true }).click()
  await page.getByRole('heading', { name: 'Merci, votre message est arrivé' }).waitFor()
  await p.goto(`${SITE}/messages`)
  await p.getByRole('button', { name: 'Effacer le message de Ada' }).click()
  await p.getByRole('button', { name: 'Effacer', exact: true }).click()
  await p.getByRole('heading', { name: 'Aucun message en attente' }).waitFor()
  await page.context().close()
})

test('la vidéo ne se charge qu\'au clic, avec ses sous-titres', async () => {
  const page = await onglet(), demandes: string[] = []
  page.on('request', r => demandes.push(r.url()))
  await page.goto(SITE)
  await pret(page)
  const bouton = page.getByRole('button', { name: 'Lire la vidéo : Tamis en 60 secondes' })
  await bouton.scrollIntoViewIfNeeded()
  assert.deepEqual(demandes.filter(u => u.endsWith('.mp4')), [])
  await bouton.click()
  await page.waitForFunction(() => (document.querySelector('video')?.currentTime ?? 0) > .5)
  assert.equal(await page.evaluate(() => (document.querySelector('video')!.textTracks[0]!.activeCues![0] as VTTCue).text), 'Un fichier de ventes tenu à la main, avec ses doublons et ses fautes.')
  await garder('video', page)
  await page.context().close()
})

test('sans réseau, le site le dit ; en économie, rien de lourd ne part', async () => {
  const page = await onglet(), demandes: string[] = []
  await page.goto(SITE)
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => {}))
  await page.context().setOffline(true)
  await page.goto(`${SITE}/contact`)
  await page.getByRole('heading', { name: 'Pas de connexion' }).waitFor()
  await garder('hors-ligne', page)
  await Promise.all([page.waitForEvent('load'), page.context().setOffline(false)])
  await page.goto(SITE)
  const reglage = page.getByRole('contentinfo').getByRole('switch', { name: 'Économie de données' })
  await pret(page)
  await reglage.click()
  await page.waitForFunction(() => document.documentElement.dataset.economie === '1' && document.readyState === 'complete')
  await pret(page)
  page.on('request', r => demandes.push(r.url()))
  await page.reload()
  await page.waitForTimeout(1500)
  assert.equal(await reglage.getAttribute('aria-checked'), 'true')
  // Chrome relit parfois de sa réserve une police qu'il connaît : ce qui compte est qu'aucune ne serve.
  assert.deepEqual(await page.evaluate(() => [...document.fonts].filter(f => f.status !== 'unloaded').map(f => f.family)), [])
  assert.deepEqual(demandes.filter(u => /three|\.mp4/.test(u)), [])
  await page.context().close()
})

test('aucune erreur dans la page', () => assert.deepEqual(erreurs, []))
