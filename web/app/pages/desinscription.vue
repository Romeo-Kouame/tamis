<script setup lang="ts">
/* La même réponse que l'adresse soit inscrite ou non : la page ne dit à personne qui l'est. */
useSeoMeta({ title: 'Ne plus recevoir les nouvelles', description: 'Retirez votre adresse de la liste des nouvelles de Tamis.', robots: 'noindex' })
const { occupe, dort, souci, envoyer } = useEnvoi('unsubscribe', 'Cette adresse ne semble pas valide. Vérifiez-la, puis réessayez.')
const email = ref(''), retiree = ref('')
const merci = useTemplateRef('merci')
/* Le lien de l'e-mail remplit le champ. L'adresse quitte aussitôt la barre du navigateur. */
const route = useRoute(), router = useRouter()
/* La page est écrite d'avance : Nuxt ne rend la fin de l'adresse qu'une fois la page prête. */
onMounted(() => watch(() => route.hash, (h) => {
  if (!h) return
  email.value ||= new URLSearchParams(h.slice(1)).get('email') ?? ''
  void router.replace({ hash: '' })
}, { immediate: true }))
async function retirer() {
  if (!await envoyer({ email: email.value.trim() })) return
  retiree.value = email.value.trim()
  await nextTick()
  merci.value?.focus({ preventScroll: true })
}
</script>

<template>
  <div class="w page">
    <div class="une">
      <div class="mots">
        <h1>Ne plus recevoir les nouvelles</h1>
        <p>Donnez l'adresse qui les reçoit. Elle est <mark>effacée tout de suite</mark>, sans autre question.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="lettre" /></div>
    </div>
    <div v-if="retiree" ref="merci" class="merci" tabindex="-1" role="status">
      <h2>C'est fait</h2>
      <p>{{ retiree }} ne figure plus dans la liste. Vous pourrez vous réinscrire en bas de chaque page.</p>
      <NuxtLink class="btn" to="/">Revenir à l'accueil</NuxtLink>
    </div>
    <form v-else @submit.prevent="retirer">
      <label class="champ">Votre e-mail<input v-model="email" type="email" name="email" autocomplete="email" required maxlength="254"></label>
      <AvisErreur v-model="souci" />
      <button class="btn principal" type="submit" :disabled="occupe">{{ dort ? 'Démarrage du serveur…' : occupe ? 'Un instant…' : 'Me désinscrire' }}</button>
    </form>
  </div>
</template>

<style scoped>
.page { display: grid; gap: 36px; padding-block: 24px 96px; }
.une, .mots { display: grid; gap: 18px; }
.mots p { max-width: 52ch; font-size: 18px; }
form, .merci { display: grid; justify-items: start; gap: 22px; width: min(560px, 100%); outline: none; }
form > .champ { width: 100%; }
.merci p { overflow-wrap: anywhere; }
@media (min-width: 1000px) {
  .page { padding-top: 0; }
  .une { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; padding-block: 24px 42px; }
  form, .merci { margin-inline: auto; padding-top: 16px; }
}
</style>
