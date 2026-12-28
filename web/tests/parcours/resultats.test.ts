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
  await c.addInitScript(() => location.origin !== 'null' && localStorage.setItem('tamis-visite', '1'))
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
  await p.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { polling: 50 })
  await p.getByRole('button', { name: 'J\'ai un mot de passe' }).click()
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
  await boite.getByText('Quel temps fera-t-il demain ?', { exact: true }).waitFor()
  await question.fill('Quel produit a le plus fort montant ?')
  await p.keyboard.press('Enter')
  await boite.getByRole('button', { name: /^Riz/ }).click()
  await p.waitForURL(u => u.searchParams.get('vue') === 'tableau')
  await p.getByText(/^28 lignes sélectionnées/).waitFor()
})

test('un chiffre montre les lignes qui le font', async () => {
  // Filtré sur le riz : 28 ventes de 200 à 227, soit 5 978.
  await p.getByRole('button', { name: /^Voir ces 28/ }).click()
  const preuve = p.getByRole('dialog')
  await preuve.getByText(/Ces 28\slignes donnent le total de «\sMontant\s» : 5\s978, soit 214 par ligne/).waitFor()
  assert.equal(await preuve.locator('tbody tr').count(), 28)
  await preuve.getByLabel('Ordre').selectOption('Les plus grandes d\'abord')
  await preuve.locator('tbody tr').first().getByText('227', { exact: true }).waitFor()
  await garder('lignes')
  await p.keyboard.press('Escape')
  await preuve.waitFor({ state: 'detached' })
})

test('« Comprendre » répond en une phrase, et chaque réponse a sa preuve', async () => {
  const page = await contexte.newPage()
  const aller = async (c: string) => {
    await page.goto(`${SITE}/demo?vue=comprendre&c=${c}`)
    return page.locator('.comprendre h2').first()
  }
  const dire = async (c: string, phrase: RegExp) => (await aller(c)).filter({ hasText: phrase }).waitFor()
  await dire('poids', /80\s%|total|dominent|font/)
  await dire('jours', /./)
  await dire('carte', /^Abidjan fait \d+\s% du total de «\sMarge\s», devant Bouaké/)
  await page.locator('.comprendre').getByRole('button', { name: /^Abidjan/ }).click()
  await page.getByRole('dialog', { name: 'Ville : Abidjan' }).getByText(/Ces 472\slignes/).waitFor()
  await page.keyboard.press('Escape')
  await garder('comprendre-carte', page)
  // Le créateur garde ses réglages dans l'adresse.
  await aller('libre')
  await page.getByLabel('Découpé par').selectOption('Ville')
  // Deux réglages dans le même instant : le second ne doit pas effacer le premier.
  await page.getByRole('button', { name: 'Barres', exact: true }).evaluate((b: HTMLElement) => {
    b.click()
    const titre = document.querySelector<HTMLInputElement>('.titre input')!
    titre.value = 'Ma marge'
    titre.dispatchEvent(new Event('change', { bubbles: true }))
  })
  await page.waitForURL(u => u.searchParams.get('gt') === 'Ma marge' && !!u.searchParams.get('g')?.endsWith('~barres'))
  await page.reload()
  await page.getByRole('heading', { name: 'Ma marge' }).waitFor()
  await garder('comprendre-libre', page)
  await page.close()
})

test('la démo répond aussi, sans compte', async () => {
  const page = await contexte.newPage()
  await page.goto(`${SITE}/demo?vue=decisions`)
  const boite = page.getByRole('region', { name: 'Poser une question sur ce résultat' })
  await page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { polling: 50 })
  await boite.getByRole('textbox').fill('Quel produit a la plus faible marge ?')
  await boite.getByRole('button', { name: 'Demander' }).click()
  await boite.locator('.dite', { hasText: /Savon parfumé/ }).waitFor({ timeout: 30_000 })
  await page.close()
})

test('« Et si ? » : arrêter le savon retire sa perte, et l\'adresse garde l\'essai', async () => {
  const page = await contexte.newPage()
  await page.goto(`${SITE}/demo?vue=decisions`)
  await page.getByRole('button', { name: 'Faire un essai' }).click()
  const total = page.locator('.bilan')
  await total.getByText(/6\s643\s555\sFCFA/).waitFor()
  // Le produit de la décision est déjà choisi. Au prix d'équilibre, il ne perd plus rien.
  await page.getByText(/Savon parfumé ne perd plus rien à partir de/).waitFor()
  await page.getByRole('button', { name: /^Prix à \+21/ }).click()
  assert.equal(await page.getByRole('slider', { name: 'Prix de vente' }).inputValue(), '21')
  await page.getByRole('button', { name: 'Tout arrêter' }).click()
  await total.getByText(/7\s667\s734\sFCFA/).waitFor()
  await page.waitForURL(u => u.searchParams.get('si') === 'd2~m6.m7.~2.21.0.-100')
  await page.reload()
  await total.getByText(/7\s667\s734\sFCFA/).waitFor()
  // Au clavier, un pas de curseur suffit.
  await page.getByRole('slider', { name: 'Quantités' }).press('Home')
  await page.getByRole('slider', { name: 'Quantités' }).press('ArrowRight')
  await page.waitForURL(u => u.searchParams.get('si') === 'd2~m6.m7.~2.21.0.-99')
  await page.getByRole('button', { name: 'Tout remettre à zéro' }).click()
  await total.getByText(/6\s643\s555\sFCFA/).first().waitFor()
  await page.waitForURL(u => !u.searchParams.has('si'))
  await garder('et-si', page)
  await page.close()
})

test('la présentation se pilote au clavier et au doigt, et se quitte sans perdre sa place', async () => {
  const page = await contexte.newPage()
  await page.goto(`${SITE}/demo?vue=tableau&si=d2~m6.m7.~2.0.0.-100`)
  await page.getByRole('button', { name: 'Présenter' }).first().click()
  const boite = page.getByRole('dialog', { name: 'Mode présentation' }), titre = boite.getByRole('heading')
  await titre.getByText(/Quels produits/).waitFor()
  assert.ok(await boite.getByRole('button', { name: 'Écran précédent' }).isDisabled())
  await page.keyboard.press('ArrowRight')
  await titre.getByText(/Savon parfumé est en négatif/).waitFor()
  await boite.getByText('Produit', { exact: true }).waitFor()
  await boite.getByText(/élevée/).waitFor({ state: 'detached' })
  // Un mot du métier s'explique au survol.
  await boite.getByRole('button', { name: 'moyenne par ligne' }).hover()
  await page.getByText(/Une ligne est souvent une vente/).waitFor()
  await garder('presentation', page)
  await page.keyboard.press('End')
  await titre.getByText(/Par où commencer/).waitFor()
  assert.equal(await boite.getByRole('listitem').count(), 7)
  // L'essai en cours a son écran, juste avant la fin.
  await page.keyboard.press('PageUp')
  await titre.getByText(/Savon parfumé\s: arrêt/).waitFor()
  await boite.getByText(/7\s667\s734\sFCFA/).waitFor()
  await page.waitForURL(u => u.searchParams.get('diapo') === '9')
  await boite.getByRole('button', { name: 'Quitter', exact: true }).click()
  await boite.waitFor({ state: 'detached' })
  await page.waitForURL(u => u.searchParams.get('vue') === 'tableau' && !u.searchParams.has('diapo'))
  assert.equal(await page.evaluate(() => document.fullscreenElement), null)
  // Le bouton « retour » du navigateur la ferme aussi.
  await page.getByRole('button', { name: 'Présenter' }).first().click()
  await boite.waitFor()
  await page.goBack()
  await boite.waitFor({ state: 'detached' })
  await page.waitForFunction(() => !document.fullscreenElement)
  // Un glissement du doigt vers la gauche passe à la suite.
  await page.goto(`${SITE}/demo?vue=decisions&diapo=1`)
  await titre.getByText(/Quels produits/).waitFor()
  for (const [type, x] of [['pointerdown', 600], ['pointerup', 400]] as const) await boite.dispatchEvent(type, { pointerType: 'touch', clientX: x, clientY: 300, bubbles: true })
  await titre.getByText(/Savon parfumé est en négatif/).waitFor()
  await page.keyboard.press('Escape')
  await boite.waitFor({ state: 'detached' })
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

/* Des marges irrégulières, comme en vrai : le savon rapporte moins que les autres. Le tirage est toujours le même. */
function marges(debut: string, jours: number, savon: number) {
  let graine = 7
  const hasard = () => (graine = graine * 16807 % 2147483647) / 2147483647
  return Buffer.from(`Date;Ville;Produit;Marge\n${Array.from({ length: 400 }, () => {
    const jour = new Date(Date.parse(debut) + Math.floor(hasard() * jours) * 864e5).toISOString().slice(0, 10), produit = ['Savon', 'Riz', 'Café'][Math.floor(hasard() * 3)]!
    return `${jour};${hasard() < 0.5 ? 'Bouaké' : 'Abidjan'};${produit};${Math.round((produit === 'Savon' ? savon : 7000) + (hasard() + hasard() + hasard() - 1.5) * 7000)}\n`
  }).join('')}`)
}

test('une décision suivie est mesurée dans le fichier suivant, puis oubliée', async () => {
  const analyser = async (nom: string, buffer: Buffer) => {
    await p.goto(`${SITE}/analyses/nouvelle`)
    await p.locator('input[type=file]').setInputFiles({ name: nom, mimeType: 'text/csv', buffer })
    await p.getByRole('radio', { name: /^Automatique/ }).check()
    await p.getByRole('button', { name: 'Lancer l\'analyse' }).click()
    await p.getByRole('button', { name: 'Tableau de bord' }).waitFor({ timeout: 90_000 })
  }
  await analyser('decembre.csv', marges('2025-11-01', 61, 2000))
  await p.getByRole('button', { name: /^Suivre cette décision.*Savon/ }).click()
  const envoyer = p.getByRole('button', { name: 'Commencer le suivi' })
  assert.equal(await envoyer.isDisabled(), true)
  const fenetre = p.getByRole('dialog', { name: 'Suivre cette décision' })
  await fenetre.getByLabel('Qu\'avez-vous décidé ?').fill('Prix du savon relevé')
  await fenetre.getByLabel(/^À partir de quel jour/).fill('2026-01-01')
  assert.equal(await fenetre.getByRole('radio', { name: 'monte' }).isChecked(), true)
  await garder('suivre')
  await envoyer.click()
  await p.getByRole('heading', { name: 'C\'est noté' }).waitFor()
  await p.getByRole('button', { name: 'Fermer', exact: true }).click()
  await p.getByRole('link', { name: /^Décision suivie/ }).click()
  await p.getByText('En attente d\'un fichier plus récent').waitFor()

  await analyser('janvier.csv', marges('2026-01-01', 31, 9000))
  const panneau = p.getByRole('region', { name: 'Votre décision a-t-elle marché ?' })
  await panneau.getByText('Le chiffre va dans le sens attendu').waitFor()
  await panneau.getByRole('img', { name: /^Savon : de .* à .*Le reste : de/ }).waitFor()
  await garder('suivi-mesure')
  await panneau.getByRole('link', { name: 'Toutes mes décisions suivies' }).click()
  await p.getByRole('heading', { name: 'Prix du savon relevé' }).waitFor()
  await garder('suivi')
  await p.getByRole('button', { name: /^Arrêter de suivre/ }).click()
  await p.getByRole('button', { name: 'Effacer le suivi' }).click()
  await p.getByRole('heading', { name: 'Aucune décision suivie' }).waitFor()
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
  // « Comprendre » s'ouvre aussi, mais aucune ligne ne se lit depuis un lien partagé.
  await page.getByRole('button', { name: 'Comprendre' }).click()
  await page.locator('.comprendre h2').first().waitFor()
  assert.equal(await page.getByRole('button', { name: /^Voir (les|ces) .*lignes?/ }).count(), 0)
  // Sans colonne de marge, seuls le prix et les quantités se règlent. 7 756 au total, dont 28 × 200 + 378 pour le riz.
  await page.getByRole('button', { name: 'Et si ?' }).click()
  await page.locator('.bilan').getByText(/7\s756/).waitFor()
  assert.equal(await page.getByRole('slider').count(), 2)
  await page.getByRole('combobox', { name: 'Produit' }).selectOption('Riz')
  await page.getByRole('button', { name: 'Tout arrêter' }).click()
  await page.locator('.grand').getByText(/^1\s778$/).waitFor()
  assert.ok(page.url().includes('#partage_'))
  await p.getByRole('button', { name: 'Couper le lien' }).click()
  await p.getByRole('button', { name: 'Créer le lien' }).waitFor()
  await page.reload()
  await page.getByRole('heading', { name: 'Ce lien ne fonctionne plus' }).waitFor()
  await autre.close()
  await p.getByRole('button', { name: 'Fermer' }).click()
})

test('les comparaisons changent de forme, se lisent et se filtrent dans chacune', async () => {
  const page = await contexte.newPage()
  await page.goto(`${SITE}/demo?vue=tableau`)
  await page.getByRole('button', { name: 'Détaillé' }).click()
  const formes = page.getByRole('group', { name: 'Forme des comparaisons' })
  await formes.getByRole('button', { name: 'Évolution' }).click()
  await page.waitForURL(u => u.searchParams.get('f') === 'courbes')
  // Au clavier : la flèche recule d'un mois, et toutes les courbes donnent leur valeur de ce mois.
  const riz = page.getByRole('button', { name: /^Riz 25 kg : 2\s968\s648$/ })
  await riz.focus()
  await page.keyboard.press('ArrowLeft')
  await page.getByText(/^décembre 2025 : [\d\s]+$/).waitFor({ state: 'attached' })
  assert.equal(await page.locator('.planche .date').innerText(), 'décembre 2025')
  await formes.getByRole('button', { name: 'Nuage' }).click()
  // Le nuage oppose le nombre de lignes à la marge moyenne : le savon perd de l'argent à chaque vente.
  await page.getByRole('button', { name: /^Savon parfumé : 215\slignes, −4\s\d{3}\sFCFA$/ }).click()
  await page.getByText('215 lignes sélectionnées').waitFor()
  await formes.getByRole('button', { name: 'Barres' }).click()
  await page.waitForURL(u => !u.searchParams.has('f'))
  assert.equal(await page.getByRole('button', { name: /^Savon parfumé/ }).getAttribute('aria-pressed'), 'true')
  await page.close()
})

test('une demande de clé arrive au propriétaire, qui l\'efface', async () => {
  const autre = await ouvrir(), page = await autre.newPage()
  await page.goto(`${SITE}/demander-une-cle`)
  await page.waitForFunction(() => !!(document.querySelector('#__nuxt') as unknown as { __vue_app__?: object })?.__vue_app__, undefined, { polling: 50 })
  await page.getByLabel('Votre nom').fill('Aïcha Traoré')
  await page.locator('main').getByLabel('Votre e-mail').fill('aicha@exemple.test')
  await page.getByLabel('Que voulez-vous analyser ?').fill('Les ventes de ma boutique, mois par mois.')
  const envoyer = page.getByRole('button', { name: 'Envoyer ma demande' })
  // Sans accord, rien ne part.
  await envoyer.click()
  assert.equal(new URL(page.url()).pathname, '/demander-une-cle')
  await page.locator('main').getByRole('checkbox').check()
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
