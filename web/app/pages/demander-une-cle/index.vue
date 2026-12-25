<script setup lang="ts">
import { Send } from '@lucide/vue'

useSeoMeta({ title: 'Demander une clé gratuite', description: 'Demandez une clé d\'API gratuite pour faire analyser vos propres fichiers par Tamis.' })
const { appeler, patienter } = useApi()
const nom = ref(''), email = ref(''), raison = ref(''), accord = ref(false), piege = ref('')
const occupe = ref(false), dort = ref(false), souci = ref('')
async function envoyer() {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    await patienter(() => appeler('key-requests', {
      method: 'POST',
      body: { name: nom.value.trim(), email: email.value.trim(), reason: raison.value.trim(), consent: accord.value, website: piege.value },
    }), oui => dort.value = oui)
    await navigateTo('/demander-une-cle/merci', { replace: true })
  }
  catch (e) {
    souci.value = e instanceof ErreurApi && e.status === 422 ? 'Vérifiez votre e-mail, et décrivez votre usage en dix caractères au moins.' : texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
</script>

<template>
  <div class="w page">
    <div class="une">
      <div class="mots">
        <h1>Demander une clé gratuite</h1>
        <p>Avec une clé, votre programme envoie <mark>vos propres fichiers</mark> à Tamis et reçoit les décisions, 20 fois par jour. L'auteur lit chaque demande et répond par e-mail.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="cle" /></div>
    </div>
    <form @submit.prevent="envoyer">
      <label class="champ">Votre nom<input v-model="nom" type="text" name="name" autocomplete="name" required maxlength="60"></label>
      <label class="champ">Votre e-mail<input v-model="email" type="email" name="email" autocomplete="email" required maxlength="254"><span class="aide">La réponse arrive à cette adresse.</span></label>
      <label class="champ">Que voulez-vous analyser ?<textarea v-model="raison" name="reason" rows="4" required minlength="10" maxlength="500" placeholder="Les ventes de ma boutique, pour savoir quels produits garder." /><span class="aide num">{{ raison.length }} sur 500</span></label>
      <!-- Piège à robots : invisible, et hors du parcours au clavier. -->
      <label class="piege" aria-hidden="true">Site web<input v-model="piege" type="text" name="website" tabindex="-1" autocomplete="off"></label>
      <label class="accord"><input v-model="accord" type="checkbox" required><span>J'accepte que mon nom, mon e-mail et ma demande servent à me répondre. Ils sont effacés après la réponse, au plus tard au bout de 60 jours. <NuxtLink to="/confidentialite#demande-cle">En savoir plus</NuxtLink></span></label>
      <p v-if="souci" class="avis erreur" role="alert">{{ souci }}</p>
      <button class="btn principal envoi" :class="{ parti: occupe }" type="submit" :disabled="occupe"><Send :size="20" :stroke-width="1.75" aria-hidden="true" />{{ dort ? 'Démarrage du serveur…' : occupe ? 'Envoi…' : 'Envoyer ma demande' }}</button>
    </form>
  </div>
</template>

<style scoped>
.page { display: grid; gap: 36px; padding-block: 24px 96px; }
.une, .mots { display: grid; gap: 18px; }
.mots p { max-width: 52ch; font-size: 18px; }
form { display: grid; gap: 22px; width: min(640px, 100%); justify-items: start; }
form > * { width: 100%; }
textarea { resize: vertical; }
.accord { display: flex; align-items: flex-start; gap: 14px; cursor: pointer; }
.accord input { flex: none; width: 24px; height: 24px; margin: 1px 0 0; accent-color: var(--action); }
.piege { position: absolute; left: -9999px; width: 1px; height: 1px; overflow: hidden; }
form .btn { width: auto; }
/* L'avion décolle quand la demande part vraiment, et revient si elle échoue. */
.envoi svg { transition: transform .45s var(--sortie); }
.envoi:hover:enabled svg { transform: translate(3px, -3px) rotate(6deg); }
.envoi.parti svg { transform: translate(90px, -60px) rotate(14deg) scale(.6); opacity: 0; transition: transform .7s cubic-bezier(.5, -.3, .7, .4), opacity .25s .4s; }
@media (max-width: 480px) { form .btn { width: 100%; } }
@media (min-width: 1000px) {
  .page { padding-top: 0; }
  .une { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; padding-block: 24px 42px; }
  form { margin-inline: auto; padding-top: 16px; }
}
</style>
