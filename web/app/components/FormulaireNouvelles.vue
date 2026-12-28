<script setup lang="ts">
/* L'inscription aux nouvelles, dans le pied de page. La confirmation prend la place du formulaire. */
const { occupe, dort, souci, envoyer } = useEnvoi('subscribers', 'Cette adresse ne semble pas valide. Vérifiez-la, puis réessayez.')
const email = ref(''), accord = ref(false), piege = ref(''), inscrit = ref('')
const merci = useTemplateRef('merci')
async function inscrire() {
  if (!await envoyer({ email: email.value.trim(), consent: accord.value, website: piege.value })) return
  inscrit.value = email.value.trim()
  await nextTick()
  merci.value?.focus({ preventScroll: true })
}
</script>

<template>
  <div v-if="inscrit" ref="merci" class="merci" tabindex="-1" role="status">
    <strong>Merci, c'est noté.</strong>
    <p>Les prochaines nouvelles partiront vers {{ inscrit }}. Pour ne plus rien recevoir, <NuxtLink to="/desinscription">désinscrivez-vous</NuxtLink> quand vous voulez.</p>
  </div>
  <form v-else aria-label="Recevoir les nouvelles" @submit.prevent="inscrire">
    <div class="ligne">
      <label class="cache" for="nouvelles-email">Votre e-mail, pour les nouvelles</label>
      <input id="nouvelles-email" v-model="email" type="email" name="email" autocomplete="email" required maxlength="254" placeholder="vous@exemple.com">
      <button class="btn citron" type="submit" :disabled="occupe">{{ dort ? $t('Démarrage…') : occupe ? $t('Envoi…') : $t('M\'inscrire') }}</button>
    </div>
    <label class="piege" aria-hidden="true">Site web<input v-model="piege" type="text" name="website" tabindex="-1" autocomplete="off"></label>
    <label class="accord"><input v-model="accord" type="checkbox" required><span>J'accepte de recevoir les nouvelles de Tamis à cette adresse. <NuxtLink to="/confidentialite#nouvelles">En savoir plus</NuxtLink></span></label>
    <AvisErreur v-model="souci" />
  </form>
</template>

<style scoped>
form, .merci { display: grid; gap: 14px; outline: none; }
.ligne { display: flex; gap: 10px; }
.ligne input { flex: 1; min-height: 52px; padding: 11px 16px; border: 1px solid #aab1ff; border-radius: 12px; background: #ffffff14; color: #fff; font: inherit; }
.ligne input::placeholder { color: #c5caf0; }
.ligne .btn { min-height: 52px; }
.accord { font-size: 15px; }
.merci strong { font: 700 22px/1.25 var(--titres); color: #fff; }
.merci p { text-align: left; overflow-wrap: anywhere; }
@media (max-width: 480px) { .ligne { flex-direction: column; } }
</style>
