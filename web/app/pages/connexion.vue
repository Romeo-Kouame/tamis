<script setup lang="ts">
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
  <div class="w page">
    <div class="texte">
      <div class="tamis"><SculptureGrains forme="cadenas" /></div>
      <h1>Votre espace d'analyse</h1>
      <p>Cet accès est <mark>réservé au propriétaire</mark> de Tamis. Pour voir une analyse complète sans compte, ouvrez la <NuxtLink to="/demo">démo</NuxtLink>. Pour utiliser l'API, <NuxtLink to="/demander-une-cle">demandez une clé</NuxtLink>. La <NuxtLink to="/documentation">documentation</NuxtLink> explique comment faire.</p>
    </div>
    <form @submit.prevent="envoyer">
      <label class="champ">Email<input v-model="email" type="email" name="email" autocomplete="username" required maxlength="254" :aria-invalid="!!souci"></label>
      <label class="champ">Mot de passe<input ref="champ" v-model="motDePasse" type="password" name="password" autocomplete="current-password" required maxlength="200" :aria-invalid="!!souci"></label>
      <p v-if="souci" class="avis erreur" role="alert">{{ souci }}</p>
      <button class="btn principal" type="submit" :disabled="occupe">{{ dort ? 'Démarrage du serveur…' : occupe ? 'Connexion…' : 'Se connecter' }}</button>
      <p v-if="dort" class="petit muet" role="status">Le serveur s'endort quand personne ne l'utilise. Il répond en général en moins d'une minute.</p>
    </form>
  </div>
</template>

<style scoped>
.page { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 420px); gap: 40px 96px; align-items: center; padding-block: clamp(48px, 9vw, 120px); }
.texte { display: grid; gap: 18px; }
.texte p { max-width: 52ch; font-size: 18px; }
form { display: grid; gap: 20px; }
.tamis { display: none; }
/* Sur ordinateur, deux moitiés : le tamis à gauche, le formulaire à droite. */
@media (min-width: 1000px) {
  .page { grid-template-columns: minmax(0, 1.25fr) minmax(380px, 1fr); gap: 0; max-width: none; padding: 0; min-height: calc(100svh - var(--nav)); align-items: stretch; }
  .texte { --action: #fff; position: relative; align-content: start; padding: clamp(56px, 6vw, 112px) 40px 56px max(3vw, (100vw - var(--large)) / 2); --marque: #ffffff2b; background: radial-gradient(75% 60% at 55% 72%, var(--lueur), transparent 75%), var(--indigo); color: #fff; }
  /* Cette moitié s'étend et devient le haut de la page des analyses. */
  :root:not(.change-theme) .texte { view-transition-name: scene; }
  .texte > :not(.tamis) { position: relative; max-width: 460px; }
  .texte h1 { font-size: clamp(40px, 3.3vw, 60px); }
  .tamis { display: block; min-height: 300px; }
  .texte { grid-template-rows: auto auto minmax(300px, 1fr); }
  form { width: min(440px, 100%); padding: 40px 32px; place-self: center; }
}
@media (max-width: 820px) { .page { grid-template-columns: minmax(0, 1fr); } }
</style>
