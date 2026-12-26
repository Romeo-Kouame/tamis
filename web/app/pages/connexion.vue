<script setup lang="ts">
/* Une page nue : ni pied de page, ni bouton flottant. Rien ne recouvre le formulaire. */
definePageMeta({ nu: true })
useSeoMeta({ title: 'Connexion', description: 'Accès du propriétaire de Tamis.', robots: 'noindex' })
const compte = useCompte(), route = useRoute(), { appeler, patienter } = useApi()
const email = ref(''), motDePasse = ref('')
const occupe = ref(false), dort = ref(false), souci = ref('')
const champ = useTemplateRef('champ')
const entrer = () => navigateTo(adresseInterne(route.query.suite), { replace: true })

/* Déjà connecté ? Cet appel réveille aussi le serveur pendant la saisie. */
onMounted(async () => {
  try {
    compte.value ??= await appeler<Compte>('me')
    await entrer()
  }
  catch { /* pas de session, ou serveur endormi : le formulaire suffit */ }
})
async function envoyer() {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    await patienter(() => appeler('session', { method: 'POST', body: { email: email.value, password: motDePasse.value } }), oui => dort.value = oui)
    compte.value = await appeler<Compte>('me')
    await entrer()
  }
  catch (e) {
    souci.value = texteErreur(e)
    motDePasse.value = ''
    await nextTick()
    champ.value?.focus()
  }
  finally {
    occupe.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="tamis"><SculptureGrains forme="cadenas" /></div>
    <form class="verre" @submit.prevent="envoyer">
      <div>
        <h1>Votre espace d'analyse</h1>
        <p>Accès réservé au propriétaire de Tamis.</p>
      </div>
      <label class="champ">Email<input v-model="email" type="email" name="email" autocomplete="username" required maxlength="254" :aria-invalid="!!souci"></label>
      <label class="champ">Mot de passe<input ref="champ" v-model="motDePasse" type="password" name="password" autocomplete="current-password" required maxlength="200" :aria-invalid="!!souci"></label>
      <button class="btn citron" type="submit" :disabled="occupe">{{ dort ? 'Démarrage du serveur…' : occupe ? 'Connexion…' : 'Se connecter' }}</button>
      <!-- Une seule ligne à la fois sous le bouton : le panneau garde sa taille, et la page ne défile pas. -->
      <AvisErreur v-if="souci" v-model="souci" />
      <p v-else-if="dort" class="note" role="status">Le serveur s'endort quand personne ne l'utilise. Il répond en général en moins d'une minute.</p>
      <p v-else class="note">Pas de compte ? <NuxtLink to="/demo">Voyez la démo</NuxtLink> ou <NuxtLink to="/demander-une-cle">demandez une clé</NuxtLink>.</p>
    </form>
  </div>
</template>

<style scoped>
/* Tout tient dans l'écran : le cadenas de grains remplit la scène et passe derrière une plaque de verre. */
.page {
  position: relative; isolation: isolate; display: grid; align-items: center; overflow: clip;
  min-height: calc(100svh - var(--nav)); padding: 20px max(16px, 3vw, (100vw - var(--large)) / 2);
  background: radial-gradient(58vw 74% at 44% 46%, var(--lueur), transparent 78%), var(--indigo); color: #fff;
}
:root:not(.change-theme) .page { view-transition-name: scene; }
.page::after { content: ""; position: absolute; z-index: -1; inset: auto 0 0; height: 18px; background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18'%3E%3Cpath d='M0 0L18 18M18 0L0 18M0 .5H18M0 17.5H18' stroke='%23aab1ff' stroke-opacity='.55' fill='none'/%3E%3C/svg%3E") 0 0 / 18px 18px; }
/* Le cadenas glisse sous le bord du verre ; deux lueurs, derrière, montrent que la plaque est translucide. */
.tamis { position: absolute; z-index: -1; inset: 0 -5% 0 0; }
.page::before { content: ""; position: absolute; z-index: -1; right: max(-60px, (100vw - var(--large)) / 2 - 140px); width: 560px; height: 100%; background: radial-gradient(circle 190px at 78% 24%, #6fd3ffb3, transparent), radial-gradient(circle 210px at 40% 84%, #d8f24a8c, transparent); }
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
.note { min-height: 44px; font-size: 15px; }
@media (max-width: 999px) {
  .tamis { inset: 0 -20% 0 -20%; }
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
