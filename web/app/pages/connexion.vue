<script setup lang="ts">
/* Une page nue : ni pied de page, ni bouton flottant. Rien ne recouvre le formulaire.
   Qui a un compte entre avec son adresse et son mot de passe, et l'adresse est déjà écrite sur un appareil connu. Le code par e-mail
   ne sert qu'à ouvrir un compte ou à choisir un mot de passe. Google et la clé d'accès évitent même le mot de passe. */
import { Fingerprint, RotateCw } from '@lucide/vue'

definePageMeta({ nu: true })
useSeoMeta({ title: 'Connexion', description: 'Ouvrez votre espace Tamis avec votre adresse e-mail et votre mot de passe.', robots: 'noindex' })
const compte = useCompte(), route = useRoute(), ouverts = useOuverts(), google = useGoogle(), { appeler, patienter } = useApi(), cles = useCles()
type Etape = 'entrer' | 'inscrire' | 'oubli' | 'code' | 'lien' | 'google' | 'regles' | 'nouveau' | 'telephone'
const etape = ref<Etape>('entrer')
const email = ref(''), code = ref(''), motDePasse = ref(''), accord = ref(false), rester = ref(route.query.rester !== '0')
const occupe = ref(false), dort = ref(false), souci = ref(''), attente = ref(0), renvoye = ref(false), rate = ref(false)
const connu = ref<Connu | null>(null), empreinte = ref(false), parGoogle = ref(false), dejaUn = ref(false)
const forme = useTemplateRef('forme')
/* Le propriétaire peut avoir un deuxième verrou : son mot de passe n'ouvre alors qu'une étape de plus. */
let ticket = ''
/* Sur un réseau lent, on tape avant que la page soit prête : ce qui est déjà écrit reste. */
if (import.meta.client && useNuxtApp().isHydrating) {
  const deja = (nom: string) => document.querySelector<HTMLInputElement>(`form.verre input[name=${nom}]`)?.value ?? ''
  email.value = deja('email')
  motDePasse.value = deja('password')
}
const entrer = () => navigateTo(adresseInterne(route.query.suite, compte.value?.kind === 'owner' ? '/tableau-de-bord' : undefined), { replace: true })
const versGoogle = computed(() => `/api/google/depart?${new URLSearchParams({ ...(typeof route.query.suite === 'string' && { suite: route.query.suite }), ...(!rester.value && { rester: '0' }) })}`)
/* Le premier champ vide de l'étape reçoit le clavier : le mot de passe, quand l'adresse est déjà là. */
async function viser() {
  await nextTick()
  forme.value?.querySelector<HTMLInputElement>('input:invalid')?.focus()
}
function aller(e: Etape) {
  etape.value = e
  renvoye.value = rate.value = false
  souci.value = motDePasse.value = ''
  void viser()
}

const RETOURS: Record<string, string> = {
  annule: 'Vous avez quitté Google avant la fin. Recommencez, ou entrez avec votre mot de passe.',
  panne: 'La connexion avec Google n\'a pas abouti. Recommencez, ou entrez avec votre mot de passe.',
  code: 'Google ne gère pas lui-même cette adresse. Un code par e-mail confirmera qu\'elle est à vous.',
}
/* Déjà connecté ? Cet appel réveille aussi le serveur pendant la saisie. */
onMounted(async () => {
  const lien = new URLSearchParams(location.hash.slice(1)), retour = route.query.google
  // Le code et l'adresse quittent aussitôt la barre d'adresse et l'historique.
  if (location.hash) history.replaceState(history.state, '', location.pathname + location.search)
  empreinte.value = clePossible()
  connu.value = lireConnu()
  email.value = lien.get('email') ?? (email.value || connu.value?.email || '')
  if (/^\d{6}$/.test(lien.get('code') ?? '') && email.value) {
    code.value = lien.get('code')!
    etape.value = 'lien'
  }
  else if (retour === 'ok') {
    parGoogle.value = true
    etape.value = 'google'
    return void envoyer()
  }
  else if (typeof retour === 'string' && RETOURS[retour]) {
    if (retour === 'code') etape.value = 'inscrire'
    souci.value = RETOURS[retour]!
  }
  if (connu.value) void viser()
  try {
    compte.value ??= await appeler<Compte>('me')
    await entrer()
  }
  catch { /* pas de session, ou serveur endormi : le formulaire suffit */ }
})
let minuteur: ReturnType<typeof setInterval> | undefined
onBeforeUnmount(() => clearInterval(minuteur))
function patienterAvantRenvoi() {
  clearInterval(minuteur)
  attente.value = 45
  minuteur = setInterval(() => --attente.value || clearInterval(minuteur), 1000)
}
const dormir = (oui: boolean) => dort.value = oui
const poster = (chemin: string, body: object) => patienter(() => appeler(chemin, { method: 'POST', body: body as Record<string, unknown> }), dormir)
async function demanderCode() {
  await poster('codes', { email: email.value.trim() })
  code.value = ''
  patienterAvantRenvoi()
  aller('code')
}
async function parMotDePasse() {
  const r = await poster('session', { email: email.value, password: motDePasse.value, remember: rester.value }) as { ticket?: string } | undefined
  if (!r?.ticket) return ouvrir('motdepasse')
  ticket = r.ticket
  code.value = ''
  aller('telephone')
}
async function parTelephone() {
  await poster('session/second', { ticket, code: code.value.trim() })
  await ouvrir('motdepasse')
}
/** L'adresse est prouvée : reste à choisir le mot de passe des prochaines fois. */
async function donnerCode() {
  await poster('codes/check', { email: email.value.trim(), code: code.value.replace(/\s/g, ''), consent: accord.value, remember: rester.value })
  await reconnaitre('code')
  if (accord.value) return
  dejaUn.value = (await appeler<{ has_password: boolean }>('entry')).has_password
  aller('nouveau')
}
/* Le compte est créé avant son mot de passe : si le second échoue, le code, lui, ne sert plus. */
async function creerCompte() {
  if (!compte.value) await (parGoogle.value ? finirGoogle() : donnerCode())
  if (!parGoogle.value) await choisir()
}
async function choisir() {
  await poster('password', { password: motDePasse.value })
  await ouvrir('motdepasse')
}
async function finirGoogle() {
  await poster('google', { consent: accord.value })
  await ouvrir('google')
}
async function parCle() {
  await cles.entrer(rester.value, dormir)
  await ouvrir('cle')
}
async function reconnaitre(par: Facon) {
  compte.value = await appeler<Compte>('me')
  const moi = compte.value.email ?? '', cle = par === 'cle' || (connu.value?.email === moi && connu.value.cle)
  retenir(rester.value ? { email: moi, par, cle } : null)
}
async function ouvrir(par: Facon) {
  await reconnaitre(par)
  await entrer()
}
/** Une action à la fois ; son erreur s'affiche au même endroit. */
async function agir(action: () => Promise<unknown>, rater: (e: unknown) => unknown) {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    await action()
  }
  catch (e) {
    rater(e)
  }
  finally {
    occupe.value = false
  }
}
const ACTIONS: Record<Etape, () => Promise<unknown>> = {
  entrer: parMotDePasse, inscrire: demanderCode, oubli: demanderCode, code: donnerCode, lien: donnerCode, google: finirGoogle, regles: creerCompte, nouveau: choisir, telephone: parTelephone,
}
const envoyer = () => agir(ACTIONS[etape.value], (e) => {
  const raison = e instanceof ErreurApi ? e.code : ''
  // L'adresse est vérifiée, mais aucun compte n'existe encore : il reste à accepter les règles.
  if (raison === 'consent_needed') return aller('regles')
  if (raison === 'wrong_code') {
    if (etape.value !== 'telephone') etape.value = 'code'
    code.value = ''
  }
  // Cinq minutes ont passé : le mot de passe est à redonner.
  if (raison === 'ticket_expired') etape.value = 'entrer'
  if (etape.value === 'google' || (parGoogle.value && raison === 'google_expired')) {
    parGoogle.value = false
    etape.value = 'entrer'
  }
  rate.value = raison === 'wrong_credentials'
  if (rate.value) motDePasse.value = ''
  souci.value = texteCle(e)
  void viser()
})
const ouvrirParCle = () => agir(parCle, e => cleAnnulee(e) || (souci.value = texteCle(e)))
const renvoyer = () => attente.value || agir(async () => {
  await demanderCode()
  renvoye.value = true
}, e => souci.value = texteErreur(e))
/** Qui entrait par code n'a pas encore de mot de passe : mieux vaut le lui dire avant un refus. */
const sansMot = computed(() => connu.value?.par === 'code' && email.value === connu.value.email)

const TEXTES: Record<Etape, { titre: string, action: string, encours: string }> = {
  entrer: { titre: 'Votre espace d\'analyse', action: 'Se connecter', encours: 'Connexion…' },
  inscrire: { titre: 'Créez votre compte', action: 'Recevoir mon code', encours: 'Envoi du code…' },
  oubli: { titre: 'Choisir un mot de passe', action: 'Recevoir mon code', encours: 'Envoi du code…' },
  code: { titre: 'Regardez vos e-mails', action: 'Continuer', encours: 'Vérification…' },
  lien: { titre: 'Votre espace d\'analyse', action: 'Ouvrir mon espace', encours: 'Ouverture…' },
  google: { titre: 'Encore un instant', action: 'Ouverture…', encours: 'Ouverture…' },
  regles: { titre: 'Une dernière chose', action: 'Créer mon compte', encours: 'Création…' },
  nouveau: { titre: 'Votre mot de passe', action: 'Enregistrer et entrer', encours: 'Enregistrement…' },
  telephone: { titre: 'Le code de votre téléphone', action: 'Ouvrir mon espace', encours: 'Vérification…' },
}
</script>

<template>
  <div class="page">
    <div class="tamis"><SculptureGrains :forme="etape === 'code' ? 'lettre' : 'cadenas'" /></div>
    <form ref="forme" class="verre" :class="{ court: etape === 'lien' || etape === 'google' }" @submit.prevent="envoyer">
      <div>
        <h1>{{ etape === 'entrer' && connu ? 'Bon retour' : TEXTES[etape].titre }}</h1>
        <p v-if="etape === 'inscrire'">Gratuit : 5 analyses par jour. Un code vérifie votre adresse, une seule fois.</p>
        <p v-else-if="etape === 'oubli'">Un code vérifie que cette adresse est à vous. Vous choisissez ensuite votre mot de passe.</p>
        <p v-else-if="etape === 'lien'">Vous allez ouvrir l'espace de <strong class="adresse">{{ email }}</strong>.</p>
        <p v-else-if="etape === 'google'" role="status">Google a confirmé votre adresse. Votre espace s'ouvre.</p>
        <p v-else-if="etape === 'code'" role="status">{{ renvoye ? 'Un nouveau message est parti vers' : 'Un message est parti vers' }} <strong class="adresse">{{ email }}</strong>. {{ renvoye ? 'Le code précédent ne sert plus.' : 'Touchez son bouton ou recopiez son code. Rien reçu ? Voyez les indésirables.' }}</p>
        <p v-else-if="etape === 'regles'">Votre adresse est vérifiée. {{ parGoogle ? 'Vos fichiers sont effacés au bout de 7 jours.' : 'Choisissez le mot de passe de vos prochaines visites.' }}</p>
        <p v-else-if="etape === 'telephone'">Ouvrez votre application de codes et recopiez les 6 chiffres de Tamis. Téléphone perdu ? Un code de secours marche aussi.</p>
        <p v-else-if="etape === 'nouveau'">La prochaine fois, votre adresse et ce mot de passe suffiront.</p>
      </div>
      <template v-if="etape === 'entrer' || etape === 'inscrire'">
        <div v-if="google || (empreinte && etape === 'entrer')" class="rapides">
          <a v-if="google" class="btn blanc" :href="versGoogle"><LogoGoogle />Continuer avec Google</a>
          <button v-if="empreinte && etape === 'entrer'" class="btn renvoi" type="button" :disabled="occupe" @click="ouvrirParCle"><Fingerprint :size="21" :stroke-width="1.75" aria-hidden="true" /><span>{{ google ? 'Clé d\'accès' : 'Entrer avec ma clé d\'accès' }}</span></button>
        </div>
        <p v-if="google || (empreinte && etape === 'entrer')" class="ou"><span>ou</span></p>
      </template>
      <label v-if="['entrer', 'inscrire', 'oubli'].includes(etape)" class="champ">Email<input v-model="email" type="email" name="email" :autocomplete="etape === 'entrer' ? 'username' : 'email'" required maxlength="254"></label>
      <!-- Pour le trousseau du navigateur : il range le mot de passe avec la bonne adresse. -->
      <input v-else-if="etape === 'nouveau' || etape === 'regles'" class="cache" type="email" name="email" :value="email" autocomplete="username" readonly tabindex="-1" aria-hidden="true">
      <ChampMotDePasse v-if="etape === 'entrer'" v-model="motDePasse" />
      <ChampMotDePasse v-else-if="etape === 'nouveau' || (etape === 'regles' && !parGoogle)" v-model="motDePasse" neuf />
      <label v-if="etape === 'code'" class="champ">Code<input v-model="code" class="code num" type="text" name="code" inputmode="numeric" autocomplete="one-time-code" pattern="\s*(\d\s*){6}" title="Les 6 chiffres reçus par e-mail" required maxlength="12"></label>
      <label v-if="etape === 'telephone'" class="champ">Code<input v-model="code" class="num" type="text" name="code" autocomplete="one-time-code" autocapitalize="off" spellcheck="false" required minlength="6" maxlength="20"></label>
      <label v-if="etape === 'regles'" class="accord"><input v-model="accord" type="checkbox" required><span>J'ai 16 ans ou plus, ou l'accord de mes parents. J'accepte les <a href="/conditions" target="_blank" rel="noopener">conditions</a> et la <a href="/confidentialite#compte" target="_blank" rel="noopener">politique de confidentialité</a>.</span></label>
      <label v-if="['entrer', 'inscrire', 'lien'].includes(etape)" class="accord"><input v-model="rester" type="checkbox"><span>Rester connecté sur cet appareil</span></label>
      <button v-if="etape !== 'google'" class="btn citron" type="submit" :disabled="occupe">{{ dort ? 'Démarrage du serveur…' : occupe ? TEXTES[etape].encours : TEXTES[etape].action }}</button>
      <p v-if="dort" class="note" role="status">Le serveur s'endort quand personne ne l'utilise. Il répond en général en moins d'une minute.</p>
      <template v-else-if="etape === 'code'">
        <button class="btn renvoi" type="button" :disabled="!!attente || occupe" @click="renvoyer"><RotateCw :size="19" :stroke-width="2" aria-hidden="true" />Renvoyer le code<span v-if="attente" class="num">dans {{ attente }}&nbsp;s</span></button>
        <p class="note duo"><button type="button" @click="aller('entrer')">Changer d'adresse</button></p>
      </template>
      <p v-else-if="etape === 'regles'" class="note">Vous pourrez supprimer votre compte à tout moment.</p>
      <p v-else-if="etape === 'nouveau' && dejaUn" class="note duo"><button type="button" @click="entrer">Garder mon mot de passe actuel</button></p>
      <p v-else-if="etape === 'oubli' || etape === 'inscrire' || etape === 'telephone'" class="note duo"><button type="button" @click="aller('entrer')">{{ etape === 'inscrire' ? 'J\'ai déjà un compte' : 'Revenir à la connexion' }}</button></p>
      <template v-else-if="etape === 'entrer'">
        <p v-if="ouverts && (sansMot || rate)" class="note conseil">{{ rate ? 'Oublié ou jamais choisi ?' : 'On entre maintenant avec un mot de passe.' }} <button type="button" @click="aller('oubli')">Choisir mon mot de passe</button></p>
        <p v-else-if="ouverts" class="note duo"><button type="button" @click="aller('inscrire')">Créer un compte</button><button type="button" @click="aller('oubli')">Mot de passe oublié&nbsp;?</button></p>
        <p v-else class="note">Pas de compte ? <NuxtLink to="/demo">Voyez la démo</NuxtLink> ou <NuxtLink to="/demander-une-cle">demandez une clé</NuxtLink>.</p>
      </template>
      <AvisErreur v-model="souci" />
    </form>
  </div>
</template>

<style scoped>
/* Tout tient dans l'écran : le cadenas de grains occupe l'espace libre à gauche, le formulaire est à droite sur une plaque de verre. */
.page {
  --bord: max(16px, 3vw, (100vw - var(--large)) / 2);
  position: relative; isolation: isolate; display: grid; align-items: center; overflow: clip;
  min-height: calc(100svh - var(--nav)); padding: 20px var(--bord);
  background: radial-gradient(52vw 74% at calc((100vw - 440px) / 2) 48%, var(--lueur), transparent 78%), var(--indigo); color: #fff;
}
:root:not(.change-theme) .page { view-transition-name: scene; }
/* Deux lueurs, derrière, montrent que la plaque est translucide. */
.tamis { position: absolute; z-index: -1; inset: 0 calc(var(--bord) + 440px + 24px) 0 var(--bord); }
.page::before { content: ""; position: absolute; z-index: -1; right: calc(max(-60px, (100vw - var(--large)) / 2 - 140px) - 100px); width: 660px; height: 100%; background: radial-gradient(circle 190px at 437px 24%, #6fd3ffb3, transparent), radial-gradient(circle 210px at 224px 84%, #d8f24a8c, transparent); }
.verre {
  --action: #fff; --marque: #ffffff2b;
  display: grid; gap: 18px; justify-self: end; width: min(440px, 100%); padding: 32px;
  border: 1px solid #ffffff40; border-radius: 24px;
  background: linear-gradient(150deg, #ffffff24, #ffffff08 46%), #11153e8c;
  box-shadow: inset 0 1px 0 #ffffff5c, 0 40px 80px -32px #05071acc;
  -webkit-backdrop-filter: blur(18px) saturate(1.5); backdrop-filter: blur(18px) saturate(1.5);
}
h1 { margin-bottom: 8px; font-size: clamp(28px, 2.4vw, 36px); }
p { text-align: left; hyphens: manual; }
.verre :deep(.champ input) { border-color: #c5caf0a6; background: #ffffff1a; color: #fff; }
.verre :deep(.champ input:focus-visible) { background: #ffffff2b; }
/* Un champ rempli par le navigateur garde la couleur du verre. */
.verre :deep(.champ input:is(:autofill, :-webkit-autofill)) { -webkit-text-fill-color: #fff; caret-color: #fff; box-shadow: inset 0 0 0 40px #2b3270; }
.btn { width: 100%; min-height: 52px; }
.verre :focus-visible { outline-color: #fff; }
/* En attente, il reste lisible : on voit qu'il existe et quand il servira. */
.renvoi { --plein: #3a4390; border-color: #ffffff59; background: #ffffff1f; color: #fff; }
.renvoi:hover:enabled { background: #ffffff33; }
.renvoi:disabled { border-color: #ffffff40; background: transparent; color: #d3d8ff; }
.note { min-height: 44px; font-size: 15px; }
.duo { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 20px; }
.duo > * { display: inline-flex; align-items: center; min-height: 44px; padding: 0; border: 0; border-radius: 6px; background: none; color: #fff; font: inherit; font-weight: 600; text-decoration: underline 1px; text-underline-offset: 4px; cursor: pointer; }
.duo > :disabled { color: #c5caf0; font-weight: 400; text-decoration: none; cursor: default; }
.conseil button { padding: 6px 0; border: 0; background: none; color: #fff; font: inherit; font-weight: 600; text-decoration: underline 1px; text-underline-offset: 4px; cursor: pointer; }
.adresse { overflow-wrap: anywhere; }
.verre .champ .code { font-size: 28px; font-weight: 700; letter-spacing: .3em; }
.accord a { color: #fff; }
/* --- Entrer sans attendre d'e-mail --- */
.rapides { display: flex; gap: 10px; }
.rapides > * { flex: 1 1 auto; width: auto; gap: 8px; padding-inline: 9px; white-space: nowrap; }
.verre :deep(.btn svg) { flex: none; }
.blanc { --plein: #fff; border-color: #fff; background: #fff; color: #1f1f1f; }
.blanc:hover { background: #eef0fb; }
.ou { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 14px; color: #d3d8ff; font-size: 15px; line-height: 1; }
.ou::before, .ou::after { content: ""; height: 1px; background: #ffffff40; }
.accord input { accent-color: var(--citron, #d8f24a); }
@media (max-width: 999px) {
  .tamis { inset: 0 -20% 0 -20%; }
  .page { background: radial-gradient(90vw 74% at 50% 46%, var(--lueur), transparent 78%), var(--indigo); }
  .verre { justify-self: center; padding: 28px 24px; }
}
@media (max-height: 780px) {
  .page { padding-block: 6px; }
  .verre { gap: 9px; padding-block: 16px 6px; }
  .verre :deep(.champ) { gap: 3px; }
  .court { padding-bottom: 24px; }
  h1 { margin-bottom: 2px; font-size: 26px; }
  .btn, .verre :deep(.champ input) { min-height: 46px; }
}
@media (max-width: 420px) { h1 { font-size: 25px; } .rapides { flex-direction: column; } }
@media (max-width: 420px) and (max-height: 640px) { .page { padding-block: 4px; } .verre { gap: 9px; padding-block: 16px 10px; } .rapides { gap: 8px; } }
/* Petit téléphone : la clé d'accès se réduit à son icône, à côté de Google. */
@media (max-width: 420px) and (max-height: 700px) {
  .rapides:has(a + button) { flex-direction: row; }
  .rapides a + button { flex: none; width: 52px; }
  .rapides a + button span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
}
@media (prefers-reduced-transparency: reduce) { .verre { background: #171b48; -webkit-backdrop-filter: none; backdrop-filter: none; } }
</style>
