<script setup lang="ts">
/* Une page nue : ni pied de page, ni bouton flottant. Rien ne recouvre le formulaire.
   Un visiteur entre avec un code ou un lien reçus par e-mail, avec Google, ou avec une clé d'accès ; le propriétaire garde son mot de passe.
   Qui revient sur le même appareil retrouve sa façon d'entrer, en un clic. */
import { Fingerprint, RotateCw } from '@lucide/vue'

definePageMeta({ nu: true })
useSeoMeta({ title: 'Connexion', description: 'Ouvrez votre espace Tamis avec votre adresse e-mail.', robots: 'noindex' })
const compte = useCompte(), route = useRoute(), ouverts = useOuverts(), google = useGoogle(), { appeler, patienter } = useApi(), cles = useCles()
type Etape = 'email' | 'connu' | 'lien' | 'google' | 'code' | 'regles' | 'motdepasse' | 'cle'
const choisie = ref<Etape>('email')
const etape = computed<Etape>(() => ouverts.value === false && ['email', 'connu'].includes(choisie.value) ? 'motdepasse' : choisie.value)
const email = ref(''), code = ref(''), motDePasse = ref(''), accord = ref(false), rester = ref(route.query.rester !== '0')
const occupe = ref(false), dort = ref(false), souci = ref(''), attente = ref(0), renvoye = ref(false)
const connu = ref<Connu | null>(null), empreinte = ref(false), parGoogle = ref(false)
const forme = useTemplateRef('forme')
const entrer = () => navigateTo(adresseInterne(route.query.suite, compte.value?.kind === 'owner' ? '/tableau-de-bord' : undefined), { replace: true })
const versGoogle = computed(() => `/api/google/depart?${new URLSearchParams({ ...(typeof route.query.suite === 'string' && { suite: route.query.suite }), ...(!rester.value && { rester: '0' }) })}`)
/* Le premier champ vide de l'étape reçoit le clavier. */
async function viser() {
  await nextTick()
  forme.value?.querySelector<HTMLInputElement>('input:invalid')?.focus()
}
function aller(e: Etape) {
  choisie.value = e
  renvoye.value = false
  souci.value = ''
  void viser()
}

const RETOURS: Record<string, string> = {
  annule: 'Vous avez quitté Google avant la fin. Recommencez, ou entrez votre e-mail.',
  panne: 'La connexion avec Google n\'a pas abouti. Recommencez, ou entrez votre e-mail.',
  code: 'Google ne gère pas lui-même cette adresse. Un code par e-mail confirmera qu\'elle est à vous.',
}
/* Déjà connecté ? Cet appel réveille aussi le serveur pendant la saisie. */
onMounted(async () => {
  const lien = new URLSearchParams(location.hash.slice(1)), retour = route.query.google
  // Le code et l'adresse quittent aussitôt la barre d'adresse et l'historique.
  if (location.hash) history.replaceState(history.state, '', location.pathname + location.search)
  empreinte.value = clePossible()
  connu.value = lireConnu()
  if (/^\d{6}$/.test(lien.get('code') ?? '') && lien.get('email')) {
    email.value = lien.get('email')!
    code.value = lien.get('code')!
    choisie.value = 'lien'
  }
  else if (retour === 'ok') {
    parGoogle.value = true
    choisie.value = 'google'
    return void envoyer()
  }
  else if (typeof retour === 'string' && RETOURS[retour]) {
    email.value = lien.get('email') ?? ''
    souci.value = RETOURS[retour]!
  }
  else if (connu.value) {
    email.value = connu.value.email
    choisie.value = connu.value.par === 'motdepasse' && !connu.value.cle ? 'motdepasse' : 'connu'
  }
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
async function demanderCode() {
  await patienter(() => appeler('codes', { method: 'POST', body: { email: email.value.trim() } }), dormir)
  code.value = ''
  patienterAvantRenvoi()
  aller('code')
}
async function donnerCode() {
  await patienter(() => appeler('codes/check', { method: 'POST', body: { email: email.value.trim(), code: code.value.replace(/\s/g, ''), consent: accord.value, remember: rester.value } }), dormir)
  await ouvrir('code')
}
async function finirGoogle() {
  await patienter(() => appeler('google', { method: 'POST', body: { consent: accord.value } }), dormir)
  await ouvrir('google')
}
async function ouvrir(par: Facon) {
  compte.value = await appeler<Compte>('me')
  const moi = compte.value.email ?? '', cle = par === 'cle' || (connu.value?.email === moi && connu.value.cle)
  retenir(rester.value ? { email: moi, par, cle } : null)
  // Après un code seulement : Google et la clé sont déjà rapides.
  if (par === 'code' && rester.value && !cle && !cleRefusee() && await lecteurPresent()) return aller('cle')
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
const envoyer = () => agir(async () => {
  if (etape.value === 'email') await demanderCode()
  else if (etape.value === 'connu') await reprendre()
  else if (etape.value === 'cle') await ajouterCle()
  else if (etape.value === 'motdepasse') {
    await patienter(() => appeler('session', { method: 'POST', body: { email: email.value, password: motDePasse.value } }), dormir)
    await ouvrir('motdepasse')
  }
  else await (parGoogle.value ? finirGoogle() : donnerCode())
}, (e) => {
  // L'adresse est vérifiée, mais aucun compte n'existe encore : il reste à accepter les règles.
  if (e instanceof ErreurApi && e.code === 'consent_needed') return aller('regles')
  if (cleAnnulee(e)) return
  if (e instanceof ErreurApi && e.code === 'wrong_code') choisie.value = 'code'
  if (parGoogle.value) {
    parGoogle.value = false
    choisie.value = e instanceof ErreurApi && e.code === 'password_only' ? 'motdepasse' : 'email'
  }
  motDePasse.value = ''
  code.value = ''
  souci.value = texteCle(e)
  void viser()
})
/** Le bouton « Continuer » reprend la façon d'entrer de la dernière fois. */
const facile = computed<Facon>(() => connu.value?.cle && empreinte.value ? 'cle' : connu.value?.par === 'google' && google.value ? 'google' : 'code')
async function reprendre() {
  if (facile.value === 'cle') await parCle()
  else if (facile.value === 'google') await navigateTo(versGoogle.value, { external: true })
  else await demanderCode()
}
async function parCle() {
  await cles.entrer(rester.value, dormir)
  await ouvrir('cle')
}
const ouvrirParCle = () => agir(parCle, e => cleAnnulee(e) || (souci.value = texteCle(e)))
async function ajouterCle() {
  await cles.creer()
  retenir({ email: compte.value!.email!, par: 'code', cle: true })
  await entrer()
}
const plusTard = () => {
  refuserCle()
  return entrer()
}
function autreAdresse() {
  retenir(null)
  connu.value = null
  email.value = ''
  aller('email')
}
const renvoyer = () => attente.value || agir(async () => {
  await demanderCode()
  renvoye.value = true
}, e => souci.value = texteErreur(e))

const TEXTES: Record<Etape, { titre: string, action: string, encours: string }> = {
  email: { titre: 'Votre espace d\'analyse', action: 'Recevoir mon code', encours: 'Envoi du code…' },
  connu: { titre: 'Bon retour', action: 'Continuer', encours: 'Ouverture…' },
  lien: { titre: 'Votre espace d\'analyse', action: 'Ouvrir mon espace', encours: 'Ouverture…' },
  google: { titre: 'Encore un instant', action: 'Ouverture…', encours: 'Ouverture…' },
  code: { titre: 'Regardez vos e-mails', action: 'Ouvrir mon espace', encours: 'Vérification…' },
  regles: { titre: 'Une dernière chose', action: 'Créer mon compte', encours: 'Création…' },
  motdepasse: { titre: 'Votre espace d\'analyse', action: 'Se connecter', encours: 'Connexion…' },
  cle: { titre: 'Plus vite la prochaine fois', action: 'Activer', encours: 'Suivez votre appareil…' },
}
const FACONS: Partial<Record<Facon, string>> = { cle: 'Avec votre empreinte, votre visage ou le code de l\'appareil', google: 'Avec Google', code: 'Un code vous est envoyé par e-mail' }
</script>

<template>
  <div class="page">
    <div class="tamis"><SculptureGrains :forme="etape === 'code' ? 'lettre' : 'cadenas'" /></div>
    <form ref="forme" class="verre" :class="{ court: etape === 'lien' || etape === 'google' }" @submit.prevent="envoyer">
      <div>
        <h1>{{ TEXTES[etape].titre }}</h1>
        <p v-if="etape === 'email'">Sans mot de passe. 5 analyses gratuites par jour.</p>
        <p v-else-if="etape === 'lien'">Vous allez ouvrir l'espace de <strong class="adresse">{{ email }}</strong>.</p>
        <p v-else-if="etape === 'google'" role="status">Google a confirmé votre adresse. Votre espace s'ouvre.</p>
        <p v-else-if="etape === 'code'" role="status">{{ renvoye ? 'Un nouveau message est parti vers' : 'Un message est parti vers' }} <strong class="adresse">{{ email }}</strong>. {{ renvoye ? 'Le code précédent ne sert plus.' : 'Touchez son bouton ou recopiez son code. Rien reçu ? Voyez les indésirables.' }}</p>
        <p v-else-if="etape === 'regles'">Votre adresse est vérifiée. Vos fichiers restent les vôtres : ils sont effacés au bout de 7 jours.</p>
        <p v-else-if="etape === 'cle'">Entrez avec votre empreinte, votre visage ou le code de cet appareil, sans attendre d'e-mail. Ils restent sur l'appareil : <b>Tamis</b> ne les reçoit jamais.</p>
        <p v-else-if="etape === 'motdepasse'">Accès réservé au propriétaire de Tamis.</p>
      </div>
      <template v-if="etape === 'email'">
        <template v-if="google || empreinte">
          <div class="rapides">
            <a v-if="google" class="btn blanc" :href="versGoogle"><LogoGoogle />Continuer avec Google</a>
            <button v-if="empreinte" class="btn renvoi" type="button" :disabled="occupe" @click="ouvrirParCle"><Fingerprint :size="21" :stroke-width="1.75" aria-hidden="true" />{{ google ? 'Clé d\'accès' : 'Entrer avec ma clé d\'accès' }}</button>
          </div>
          <p class="ou"><span>ou</span></p>
        </template>
      </template>
      <label v-if="etape === 'email' || etape === 'motdepasse'" class="champ">Email<input v-model="email" type="email" name="email" :autocomplete="etape === 'email' ? 'email' : 'username'" required maxlength="254"></label>
      <label v-if="etape === 'motdepasse'" class="champ">Mot de passe<input v-model="motDePasse" type="password" name="password" autocomplete="current-password" required maxlength="200"></label>
      <label v-if="etape === 'code'" class="champ">Code<input v-model="code" class="code num" type="text" name="code" inputmode="numeric" autocomplete="one-time-code" pattern="\s*(\d\s*){6}" title="Les 6 chiffres reçus par e-mail" required maxlength="12"></label>
      <label v-if="etape === 'regles'" class="accord"><input v-model="accord" type="checkbox" required><span>J'ai 16 ans ou plus, ou l'accord de mes parents. J'accepte les <a href="/conditions" target="_blank" rel="noopener">conditions</a> et la <a href="/confidentialite#compte" target="_blank" rel="noopener">politique de confidentialité</a>.</span></label>
      <label v-if="etape === 'email' || etape === 'lien'" class="accord"><input v-model="rester" type="checkbox"><span>Rester connecté sur cet appareil</span></label>
      <button v-if="etape === 'connu'" class="connu" type="submit" :disabled="occupe">
        <span class="avatar" aria-hidden="true">{{ email[0]?.toUpperCase() }}</span>
        <span class="qui"><strong>{{ dort ? 'Démarrage du serveur…' : occupe ? TEXTES.connu.encours : 'Continuer' }}</strong><span class="adresse">{{ email }}</span></span>
        <span class="facon">{{ FACONS[facile] }}</span>
      </button>
      <button v-else-if="etape !== 'google'" class="btn citron" type="submit" :disabled="occupe"><Fingerprint v-if="etape === 'cle'" :size="21" :stroke-width="2" aria-hidden="true" />{{ dort ? 'Démarrage du serveur…' : occupe ? TEXTES[etape].encours : TEXTES[etape].action }}</button>
      <p v-if="dort" class="note" role="status">Le serveur s'endort quand personne ne l'utilise. Il répond en général en moins d'une minute.</p>
      <template v-else-if="etape === 'code'">
        <button class="btn renvoi" type="button" :disabled="!!attente || occupe" @click="renvoyer"><RotateCw :size="19" :stroke-width="2" aria-hidden="true" />Renvoyer le code<span v-if="attente" class="num">dans {{ attente }}&nbsp;s</span></button>
        <p class="note duo"><button type="button" @click="aller('email')">Changer d'adresse</button></p>
      </template>
      <p v-else-if="etape === 'cle'" class="note duo"><button type="button" @click="plusTard">Plus tard</button></p>
      <p v-else-if="etape === 'regles'" class="note">Vous pourrez supprimer votre compte à tout moment.</p>
      <p v-else-if="etape === 'connu'" class="note duo"><button v-if="connu?.par === 'motdepasse'" type="button" @click="aller('motdepasse')">Entrer avec mon mot de passe</button><button v-else-if="facile !== 'code'" type="button" :disabled="occupe" @click="agir(demanderCode, e => souci = texteErreur(e))">Recevoir un code</button><button type="button" @click="autreAdresse">Utiliser une autre adresse</button></p>
      <template v-else-if="etape === 'lien' || etape === 'google'" />
      <p v-else-if="ouverts" class="note duo"><button v-if="etape === 'email'" type="button" @click="aller('motdepasse')">J'ai un mot de passe</button><button v-else type="button" @click="aller('email')">Recevoir un code par e-mail</button><NuxtLink to="/demo">Voir la démo</NuxtLink></p>
      <p v-else class="note">Pas de compte ? <NuxtLink to="/demo">Voyez la démo</NuxtLink> ou <NuxtLink to="/demander-une-cle">demandez une clé</NuxtLink>.</p>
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
.champ input { border-color: #c5caf0a6; background: #ffffff1a; color: #fff; }
.champ input:focus-visible { background: #ffffff2b; }
/* Un champ rempli par le navigateur garde la couleur du verre. */
.champ input:is(:autofill, :-webkit-autofill) { -webkit-text-fill-color: #fff; caret-color: #fff; box-shadow: inset 0 0 0 40px #2b3270; }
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
.adresse { overflow-wrap: anywhere; }
.champ .code { font-size: 28px; font-weight: 700; letter-spacing: .3em; }
.accord a { color: #fff; }
/* --- Entrer sans attendre d'e-mail --- */
.rapides { display: flex; gap: 10px; }
.rapides > * { flex: 1 1 auto; width: auto; gap: 8px; padding-inline: 9px; white-space: nowrap; }
.verre :deep(.btn svg) { flex: none; }
.blanc { --plein: #fff; border-color: #fff; background: #fff; color: #1f1f1f; }
.blanc:hover { background: #eef0fb; }
.ou { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 14px; color: #d3d8ff; font-size: 15px; line-height: 1; }
.ou::before, .ou::after { content: ""; height: 1px; background: #ffffff40; }
/* La personne reconnue : un seul grand bouton, qui dit aussi comment elle va entrer. */
.connu { display: grid; grid-template-columns: 56px minmax(0, 1fr); align-items: center; gap: 4px 16px; padding: 18px; border: 1px solid #ffffff66; border-radius: 18px; background: #ffffff1f; color: #fff; font: inherit; text-align: left; cursor: pointer; transition: background .2s; }
.connu:hover:enabled { background: #ffffff33; }
.avatar { display: grid; place-items: center; width: 56px; height: 56px; border-radius: 50%; background: #d8f24a; color: #14173a; font: 800 27px/1 var(--titres); }
.qui { display: grid; }
.qui strong { font-size: 20px; }
.facon { grid-column: 1 / -1; margin-top: 8px; padding-top: 12px; border-top: 1px solid #ffffff33; color: #d3d8ff; font-size: 15px; }
.accord input { accent-color: var(--citron, #d8f24a); }
@media (max-width: 999px) {
  .tamis { inset: 0 -20% 0 -20%; }
  .page { background: radial-gradient(90vw 74% at 50% 46%, var(--lueur), transparent 78%), var(--indigo); }
  .verre { justify-self: center; padding: 28px 24px; }
}
@media (max-height: 640px) {
  .page { padding-block: 10px; }
  .verre { gap: 12px; padding-block: 20px 14px; }
  .court { padding-bottom: 24px; }
  h1 { margin-bottom: 2px; font-size: 26px; }
  .btn { min-height: 46px; }
}
@media (max-width: 420px) { .rapides { flex-direction: column; } }
@media (max-width: 420px) and (max-height: 640px) { .page { padding-block: 4px; } .verre { gap: 9px; padding-block: 16px 10px; } .rapides { gap: 8px; } }
@media (prefers-reduced-transparency: reduce) { .verre { background: #171b48; -webkit-backdrop-filter: none; backdrop-filter: none; } }
</style>
