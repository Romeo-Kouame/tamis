<script setup lang="ts">
/* Une page nue : ni pied de page, ni bouton flottant. Rien ne recouvre le formulaire.
   Un visiteur entre avec un code reçu par e-mail ; le propriétaire garde son mot de passe. */
import { RotateCw } from '@lucide/vue'

definePageMeta({ nu: true })
useSeoMeta({ title: 'Connexion', description: 'Ouvrez votre espace Tamis avec votre adresse e-mail.', robots: 'noindex' })
const compte = useCompte(), route = useRoute(), ouverts = useOuverts(), { appeler, patienter } = useApi()
type Etape = 'email' | 'code' | 'regles' | 'motdepasse'
const choisie = ref<Etape>('email')
const etape = computed<Etape>(() => ouverts.value === false ? 'motdepasse' : choisie.value)
const email = ref(''), code = ref(''), motDePasse = ref(''), accord = ref(false)
const occupe = ref(false), dort = ref(false), souci = ref(''), attente = ref(0), renvoye = ref(false)
const forme = useTemplateRef('forme')
const entrer = () => navigateTo(adresseInterne(route.query.suite, compte.value?.kind === 'owner' ? '/tableau-de-bord' : undefined), { replace: true })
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

/* Déjà connecté ? Cet appel réveille aussi le serveur pendant la saisie. */
onMounted(async () => {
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
async function demanderCode() {
  await patienter(() => appeler('codes', { method: 'POST', body: { email: email.value.trim() } }), oui => dort.value = oui)
  code.value = ''
  patienterAvantRenvoi()
  aller('code')
}
async function donnerCode() {
  await patienter(() => appeler('codes/check', { method: 'POST', body: { email: email.value.trim(), code: code.value.replace(/\s/g, ''), consent: accord.value } }), oui => dort.value = oui)
  await ouvrir()
}
async function ouvrir() {
  compte.value = await appeler<Compte>('me')
  await entrer()
}
async function envoyer() {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    if (etape.value === 'email') await demanderCode()
    else if (etape.value === 'motdepasse') {
      await patienter(() => appeler('session', { method: 'POST', body: { email: email.value, password: motDePasse.value } }), oui => dort.value = oui)
      await ouvrir()
    }
    else await donnerCode()
  }
  catch (e) {
    // L'adresse est vérifiée, mais aucun compte n'existe encore : il reste à accepter les règles.
    if (e instanceof ErreurApi && e.code === 'consent_needed') return aller('regles')
    if (e instanceof ErreurApi && e.code === 'wrong_code') choisie.value = 'code'
    motDePasse.value = ''
    code.value = ''
    souci.value = texteErreur(e)
    void viser()
  }
  finally {
    occupe.value = false
  }
}
async function renvoyer() {
  if (occupe.value || attente.value) return
  occupe.value = true
  souci.value = ''
  try {
    await demanderCode()
    renvoye.value = true
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
const TEXTES: Record<Etape, { titre: string, action: string, encours: string }> = {
  email: { titre: 'Votre espace d\'analyse', action: 'Recevoir mon code', encours: 'Envoi du code…' },
  code: { titre: 'Regardez vos e-mails', action: 'Ouvrir mon espace', encours: 'Vérification…' },
  regles: { titre: 'Une dernière chose', action: 'Créer mon compte', encours: 'Création…' },
  motdepasse: { titre: 'Votre espace d\'analyse', action: 'Se connecter', encours: 'Connexion…' },
}
</script>

<template>
  <div class="page">
    <div class="tamis"><SculptureGrains :forme="etape === 'code' ? 'lettre' : 'cadenas'" /></div>
    <form ref="forme" class="verre" @submit.prevent="envoyer">
      <div>
        <h1>{{ TEXTES[etape].titre }}</h1>
        <p v-if="etape === 'email'">Entrez votre e-mail : un code arrive aussitôt. Aucun mot de passe à retenir, 5 analyses gratuites par jour.</p>
        <p v-else-if="etape === 'code'" role="status">{{ renvoye ? 'Un nouveau code est parti vers' : 'Un code à 6 chiffres est parti vers' }} <strong class="adresse">{{ email }}</strong>. {{ renvoye ? 'Le précédent ne sert plus.' : 'Il peut être dans les indésirables.' }}</p>
        <p v-else-if="etape === 'regles'">Votre adresse est vérifiée. Vos fichiers restent les vôtres : ils sont effacés au bout de 7 jours.</p>
        <p v-else>Accès réservé au propriétaire de Tamis.</p>
      </div>
      <label v-if="etape === 'email' || etape === 'motdepasse'" class="champ">Email<input v-model="email" type="email" name="email" :autocomplete="etape === 'email' ? 'email' : 'username'" required maxlength="254"></label>
      <label v-if="etape === 'motdepasse'" class="champ">Mot de passe<input v-model="motDePasse" type="password" name="password" autocomplete="current-password" required maxlength="200"></label>
      <label v-if="etape === 'code'" class="champ">Code<input v-model="code" class="code num" type="text" name="code" inputmode="numeric" autocomplete="one-time-code" pattern="\s*(\d\s*){6}" title="Les 6 chiffres reçus par e-mail" required maxlength="12"></label>
      <label v-if="etape === 'regles'" class="accord"><input v-model="accord" type="checkbox" required><span>J'ai 16 ans ou plus, ou l'accord de mes parents. J'accepte les <a href="/conditions" target="_blank" rel="noopener">conditions</a> et la <a href="/confidentialite#compte" target="_blank" rel="noopener">politique de confidentialité</a>.</span></label>
      <button class="btn citron" type="submit" :disabled="occupe">{{ dort ? 'Démarrage du serveur…' : occupe ? TEXTES[etape].encours : TEXTES[etape].action }}</button>
      <p v-if="dort" class="note" role="status">Le serveur s'endort quand personne ne l'utilise. Il répond en général en moins d'une minute.</p>
      <template v-else-if="etape === 'code'">
        <button class="btn renvoi" type="button" :disabled="!!attente || occupe" @click="renvoyer"><RotateCw :size="19" :stroke-width="2" aria-hidden="true" />Renvoyer le code<span v-if="attente" class="num">dans {{ attente }}&nbsp;s</span></button>
        <p class="note duo"><button type="button" @click="aller('email')">Changer d'adresse</button></p>
      </template>
      <p v-else-if="etape === 'regles'" class="note">Vous pourrez supprimer votre compte à tout moment.</p>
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
.accord input { accent-color: var(--citron, #d8f24a); }
@media (max-width: 999px) {
  .tamis { inset: 0 -20% 0 -20%; }
  .page { background: radial-gradient(90vw 74% at 50% 46%, var(--lueur), transparent 78%), var(--indigo); }
  .verre { justify-self: center; padding: 28px 24px; }
}
@media (max-height: 640px) {
  .page { padding-block: 10px; }
  .verre { gap: 12px; padding-block: 20px 14px; }
  h1 { margin-bottom: 2px; font-size: 26px; }
  .btn { min-height: 48px; }
}
@media (prefers-reduced-transparency: reduce) { .verre { background: #171b48; -webkit-backdrop-filter: none; backdrop-filter: none; } }
</style>
