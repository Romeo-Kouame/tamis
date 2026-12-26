<script setup lang="ts">
import { Send } from '@lucide/vue'

useSeoMeta({ title: 'Contact', description: 'Une question, une idée ou un problème avec Tamis ? Écrivez à son auteur, il lit chaque message et répond par e-mail.' })
const { occupe, dort, souci, envoyer } = useEnvoi('messages', 'Vérifiez votre e-mail, et écrivez un message de dix caractères au moins.')
const nom = ref(''), email = ref(''), message = ref(''), accord = ref(false), piege = ref('')
async function partir() {
  if (await envoyer({ name: nom.value.trim(), email: email.value.trim(), body: message.value.trim(), consent: accord.value, website: piege.value }))
    await navigateTo('/contact/merci', { replace: true })
}
</script>

<template>
  <div class="w page">
    <div class="une">
      <div class="mots">
        <h1>Écrivez à l'auteur</h1>
        <p>Une question, une idée, un résultat qui vous étonne ? Romeo Kouame lit <mark>chaque message</mark> et répond par e-mail.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="lettre" /></div>
    </div>
    <div class="corps">
      <form @submit.prevent="partir">
        <div class="deux">
          <label class="champ">Votre nom<input v-model="nom" type="text" name="name" autocomplete="name" required maxlength="60"></label>
          <label class="champ">Votre e-mail<input v-model="email" type="email" name="email" autocomplete="email" required maxlength="254"></label>
        </div>
        <label class="champ">Votre message<textarea v-model="message" name="message" rows="7" required minlength="10" maxlength="2000" /><span class="aide num">{{ message.length }} sur 2 000</span></label>
        <!-- Piège à robots : invisible, et hors du parcours au clavier. -->
        <label class="piege" aria-hidden="true">Site web<input v-model="piege" type="text" name="website" tabindex="-1" autocomplete="off"></label>
        <label class="accord"><input v-model="accord" type="checkbox" required><span>J'accepte que mon nom, mon e-mail et mon message servent à me répondre. Ils sont effacés après la réponse, au plus tard au bout de 60 jours. <NuxtLink to="/confidentialite#contact">En savoir plus</NuxtLink></span></label>
        <AvisErreur v-model="souci" />
        <button class="btn principal envoi" :class="{ parti: occupe }" type="submit" :disabled="occupe"><Send :size="20" :stroke-width="1.75" aria-hidden="true" />{{ dort ? 'Démarrage du serveur…' : occupe ? 'Envoi…' : 'Envoyer le message' }}</button>
      </form>
      <aside aria-labelledby="titre-avant">
        <h2 id="titre-avant">Peut-être plus rapide</h2>
        <ul>
          <li><NuxtLink to="/demander-une-cle">Demander une clé</NuxtLink><span>pour analyser vos propres fichiers.</span></li>
          <li><NuxtLink to="/documentation">Lire la documentation</NuxtLink><span>si votre programme reçoit une erreur.</span></li>
          <li><a :href="`${CODE}/issues`">Signaler un défaut sur GitHub</a><span>si vous avez un compte. Les échanges y sont publics.</span></li>
          <li><a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a><span>depuis votre messagerie, sans formulaire.</span></li>
        </ul>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.page { display: grid; gap: 36px; padding-block: 24px 96px; }
.une, .mots { display: grid; gap: 18px; }
.mots p { max-width: 52ch; font-size: 18px; }
.corps { display: grid; gap: 48px clamp(48px, 7vw, 120px); }
form { display: grid; gap: 22px; justify-items: start; }
form > * { width: 100%; }
.deux { display: grid; gap: 22px; }
textarea { resize: vertical; }
form .btn { width: auto; }
aside { display: grid; align-content: start; gap: 8px; }
aside h2 { font-size: clamp(22px, 2vw, 30px); }
ul { margin: 0; padding: 0; list-style: none; }
li { display: grid; justify-items: start; padding-block: 12px; border-top: 1px solid var(--trait); text-align: left; }
li:first-child { border-top: 0; }
li a { display: inline-flex; align-items: center; min-height: 32px; overflow-wrap: anywhere; }
li span { color: var(--gris); }
@media (max-width: 480px) { form .btn { width: 100%; } }
@media (min-width: 640px) { .deux { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (min-width: 1000px) {
  .page { padding-top: 0; }
  .une { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; padding-block: 24px 42px; }
  .corps { grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); padding-top: 20px; }
}
</style>
