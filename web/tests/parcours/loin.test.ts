/* « Aller plus loin » : réunir, croiser, calculer, refaire, viser, prévoir et lire une base.
   Mêmes variables que parcours.test.ts, et BASE : l'adresse d'une base PostgreSQL à lire. */
import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { type Browser, type BrowserContext, chromium, type Page } from 'playwright-core'

const { SITE = 'http://127.0.0.1:3111', EMAIL = 'moi@exemple.test', MOT_DE_PASSE = 'mot-de-passe-test', BASE = '', CAPTURES } = process.env
let navigateur: Browser, contexte: BrowserContext, p: Page
const erreurs: string[] = []

before(async () => {
  navigateur = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] })
  contexte = await navigateur.newContext({ viewport: { width: 1280, height: 720 }, colorScheme: 'light', reducedMotion: 'reduce', acceptDownloads: true })
  await contexte.addInitScript(() => { localStorage.setItem('tamis-cookies', JSON.stringify({ choix: 'non', le: Date.now() })); localStorage.setItem('tamis-visite', '1') })
  p = await contexte.newPage()
  p.on('pageerror', e => erreurs.push(e.message))
  await p.goto(`${SITE}/connexion?suite=/analyses/nouvelle`)
  await p.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { polling: 50 })
  await p.getByRole('button', { name: 'J\'ai un mot de passe' }).click()
  await p.getByLabel('Email').fill(EMAIL)
  await p.getByLabel('Mot de passe').fill(MOT_DE_PASSE)
  await p.keyboard.press('Enter')
  await p.waitForURL('**/analyses/nouvelle')
})
after(async () => {
  // Les autres parcours comptent les analyses du même compte : celles-ci s'en vont.
  try {
    await p?.evaluate(async () => {
      const { items } = await fetch('/api/v1/jobs').then(r => r.json()) as { items: { id: string }[] }
      for (const { id } of items) await fetch(`/api/v1/jobs/${id}`, { method: 'DELETE', headers: { 'Content-Type': 'application/json' } })
    })
  }
  finally {
    await navigateur?.close()
  }
})
const garder = async (nom: string) => {
  if (!CAPTURES) return
  await p.waitForTimeout(400)
  await p.screenshot({ path: `${CAPTURES}/${nom}.png`, fullPage: true })
}
/* Le site écrit des espaces insécables : dans une expression, chaque espace les accepte aussi. */
const lire = (texte: string | RegExp) => p.getByText(typeof texte === 'string' ? texte : new RegExp(texte.source.replaceAll(' ', '\\s'), texte.flags)).first().waitFor({ timeout: 60_000 })
const csv = (name: string, texte: string) => ({ name, mimeType: 'text/csv', buffer: Buffer.from(texte) })
const deuxChiffres = (n: number) => String(n).padStart(2, '0')
/** Un mois de ventes : 56 lignes, 40 clients, un coût de 60 % du montant. */
const ventes = (mois: number) => csv(`ventes-${deuxChiffres(mois)}.csv`, `Date;Code client;Produit;Montant;Coût\n${Array.from({ length: 56 }, (_, i) =>
  `${deuxChiffres(i % 28 + 1)}/${deuxChiffres(mois)}/2025;C${100 + i % 40};${i % 2 ? 'Riz' : 'Café'};${1000 + 10 * i};${600 + 6 * i}\n`).join('')}`)
const clients = csv('clients.csv', `Code;Ville\n${Array.from({ length: 38 }, (_, i) => `C${100 + i};${i % 3 ? 'Bouaké' : 'Abidjan'}\n`).join('')}`)
const sansIA = () => p.getByRole('checkbox', { name: /^Explications par IA/ }).uncheck()
const lancer = () => p.getByRole('button', { name: 'Lancer l\'analyse' }).click()
const fini = () => p.getByRole('button', { name: 'Tableau de bord' }).waitFor({ timeout: 120_000 })

test('deux mois se réunissent, et une colonne calculée est essayée avant d\'être gardée', async () => {
  await p.locator('input[type=file]').first().setInputFiles([ventes(1), ventes(2)])
  await p.getByRole('button', { name: 'Retirer ventes-02.csv' }).click()
  await p.getByRole('button', { name: 'Retirer ventes-02.csv' }).waitFor({ state: 'detached' })
  await p.locator('input[type=file]').nth(1).setInputFiles(ventes(2))
  await sansIA()
  await garder('loin-fichiers')
  await lancer()
  await lire('Comment réunir vos tableaux ?')
  await lire('Mettre les lignes bout à bout')
  await lire(/Vous obtenez 112 lignes/)
  await garder('loin-reunir')
  await p.getByRole('button', { name: 'Réunir et continuer' }).click()
  await lire('Vérifiez la lecture des colonnes')
  await lire('2 tableaux mis bout à bout.')
  await p.getByRole('button', { name: 'Ajouter une colonne' }).click()
  await p.getByLabel('Nom de la colonne').fill('Marge')
  await p.getByLabel('Formule').fill('[Montant] - [Cout total]')
  await p.getByRole('button', { name: 'Ajouter', exact: true }).click()
  await lire(/Aucune colonne ne s'appelle/)
  await p.getByLabel('Formule').fill('[Montant] - [Coût]')
  await p.getByRole('button', { name: 'Ajouter', exact: true }).click()
  await lire('ligne 1 : 400')
  await garder('loin-formule')
  await p.getByRole('button', { name: 'Continuer', exact: true }).click()
  // Rien à corriger dans ces fichiers : le bouton ne parle que d'analyser.
  await p.getByRole('button', { name: 'Analyser', exact: true }).click()
  await fini()
  await p.getByRole('button', { name: 'Tableau de bord' }).click()
  await p.locator('.mesures button').filter({ hasText: 'Marge' }).waitFor()
})

test('un objectif se fixe, se retrouve après rechargement, puis se retire', async () => {
  await p.getByRole('button', { name: 'Fixer un objectif' }).click()
  await p.getByLabel('Ce que vous suivez').selectOption({ label: 'Marge' })
  await p.getByLabel('Sur quelle durée').selectOption('month')
  await p.getByLabel(/^Chiffre visé/).fill('beaucoup')
  await p.getByRole('button', { name: 'Fixer cet objectif' }).click()
  await p.locator('[role=alert]').first().waitFor()
  await p.getByLabel(/^Chiffre visé/).fill('30 000')
  await p.getByRole('button', { name: 'Fixer cet objectif' }).click()
  await p.locator('.objectifs li').waitFor()
  await p.reload()
  await p.locator('.objectifs li').waitFor({ timeout: 60_000 })
  // Chaque mois : 40 % de la somme des montants, soit 28 560. L'objectif de 30 000 n'est pas atteint.
  const texte = (await p.locator('.objectifs li').innerText()).replaceAll(/[\u00a0\u202f]/g, ' ')
  assert.match(texte, /Pas atteint\. .*il manque 1 440/)
  assert.match(texte, /28 560/)
  await garder('loin-objectif')
  await p.getByRole('button', { name: /^Retirer l'objectif/ }).click()
  await p.locator('.objectifs li').waitFor({ state: 'detached' })
})

test('sans assez de recul, la prévision se tait et dit pourquoi', async () => {
  await p.getByRole('button', { name: 'Comprendre' }).first().click()
  await p.getByRole('button', { name: 'Et ensuite ?' }).click()
  await lire('Pas encore assez de recul pour prévoir.')
})

test('une analyse terminée se refait avec une autre réponse, sans renvoyer le fichier', async () => {
  const adresse = new URL(p.url()).pathname
  await p.getByRole('button', { name: /^Modifier/ }).click()
  await lire('Que voulez-vous changer ?')
  // Une colonne existait : le formulaire est déjà ouvert.
  await p.getByRole('button', { name: 'Retirer Marge' }).click()
  await p.getByLabel('Nom de la colonne').fill('Taille')
  await p.getByLabel('Formule').fill('si([Montant] > 1300 ; "Grande" ; "Petite")')
  await p.getByRole('button', { name: 'Ajouter', exact: true }).click()
  await lire('ligne 1 : Petite')
  await garder('loin-modifier')
  await p.getByRole('button', { name: 'Refaire l\'analyse' }).click()
  await p.getByRole('button', { name: /^Modifier/ }).waitFor({ timeout: 120_000 })
  assert.equal(new URL(p.url()).pathname, adresse)
  await p.getByRole('button', { name: 'Tableau de bord' }).click()
  await p.getByRole('heading', { name: /par taille/ }).waitFor()
  assert.equal(await p.locator('.mesures button').filter({ hasText: 'Marge' }).count(), 0)
})

test('deux fichiers se croisent par leur colonne commune, même sans le même nom', async () => {
  await p.goto(`${SITE}/analyses/nouvelle`)
  await p.locator('input[type=file]').first().setInputFiles([ventes(3), clients])
  await sansIA()
  await lancer()
  await lire('Compléter ventes-03.csv avec clients.csv')
  await lire('Relier « Code client » à « Code », et ajouter « Ville ».')
  await garder('loin-croiser')
  await p.getByRole('button', { name: 'Réunir et continuer' }).click()
  await lire('Vérifiez la lecture des colonnes')
  await lire(/« ventes-03\.csv » complété par « clients\.csv » : 2 lignes sur 56 sans correspondance\./)
})

test('une table PostgreSQL devient un fichier, sans garder les identifiants', { skip: !BASE && 'aucune base donnée' }, async () => {
  await p.goto(`${SITE}/analyses/nouvelle`)
  await p.getByRole('button', { name: 'Base PostgreSQL' }).click()
  await p.getByLabel('Serveur').focus()
  await p.evaluate((adresse) => {
    const d = new DataTransfer()
    d.setData('text', adresse)
    document.activeElement!.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true }))
  }, BASE)
  assert.equal(await p.getByLabel('Nom de la base').inputValue(), new URL(BASE).pathname.slice(1))
  // Un champ se lit en entier, pas en une bande de quelques pixels.
  assert.ok((await p.getByLabel('Nom de la base').boundingBox())!.width > 250)
  await garder('loin-base')
  await p.getByRole('button', { name: 'Voir les tables' }).click()
  await p.getByLabel('Chercher une table').fill('ventes_essai')
  await p.getByRole('radio', { name: /^ventes_essai/ }).check()
  assert.equal(await p.getByRole('checkbox', { name: 'email' }).isChecked(), false)
  await garder('loin-tables')
  await p.getByRole('button', { name: 'Lire cette table' }).click()
  await lire('ventes_essai.csv')
  assert.ok(!(await p.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }))).includes('postgres'))
  await p.getByRole('radio', { name: /^Automatique/ }).check()
  await sansIA()
  await lancer()
  await fini()
  await p.goto(`${p.url().split('?')[0]}?vue=comprendre&c=prevision`)
  await lire(/^En janvier 2026, « montant » devrait être autour de/)
  await garder('loin-prevision')
})

test('la démo prévoit et suit un objectif, sans rien garder', async () => {
  await p.goto(`${SITE}/demo?vue=comprendre&c=prevision`)
  await lire(/^En janvier 2026/)
  await p.getByRole('button', { name: 'Voir en tableau' }).last().click()
  assert.equal(await p.getByRole('cell', { name: /\(prévu\)/ }).or(p.getByRole('rowheader', { name: /\(prévu\)/ })).count(), 3)
  await p.goto(`${SITE}/demo?vue=tableau`)
  await p.getByRole('button', { name: 'Fixer un objectif' }).click()
  await p.getByLabel(/^Chiffre visé/).fill('500 000')
  await p.getByRole('button', { name: 'Fixer cet objectif' }).click()
  await p.locator('.objectifs li').waitFor()
  await p.reload()
  await p.locator('.objectifs').waitFor()
  assert.equal(await p.locator('.objectifs li').count(), 0)
  assert.deepEqual(erreurs, [])
})
