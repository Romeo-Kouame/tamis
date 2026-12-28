<script setup lang="ts">
import { Inbox, Mail } from '@lucide/vue'

definePageMeta({ layout: 'prive', proprietaire: true })
useSeoMeta({ title: 'Messages', robots: 'noindex' })
const { appeler } = useApi()
const messages = ref<MessageRecu[]>(), inscrits = ref<Inscrit[]>([]), souci = ref('')
async function charger() {
  souci.value = ''
  try {
    [messages.value, inscrits.value] = await Promise.all([appeler<MessageRecu[]>('messages'), appeler<Inscrit[]>('subscribers')])
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
onMounted(charger)
/* La réponse part de la messagerie du propriétaire. Un message très long est coupé : une adresse a une taille maximale. */
const repondre = (m: MessageRecu) => `mailto:${encodeURIComponent(m.email)}?subject=${encodeURIComponent('Votre message à Tamis')}&body=${encodeURIComponent(`Bonjour ${m.name},\n\n\n\nRomeo Kouame\n\nVous aviez écrit :\n${m.body.slice(0, 900)}`)}`
const vise = ref<MessageRecu>(), confirmation = useTemplateRef('confirmation')
async function ecarter(m: MessageRecu) {
  vise.value = m
  await nextTick()
  confirmation.value?.ouvrir()
}
async function effacer() {
  await appeler(`messages/${vise.value!.id}`, { method: 'DELETE' })
  messages.value = messages.value!.filter(m => m.id !== vise.value!.id)
}
/* Chaque envoi garde son lien de désinscription : le modèle le contient déjà. */
const modele = `Bonjour,\n\n[votre nouvelle ici]\n\nRomeo Kouame\n${SITE}\n\nVous recevez ce message car vous vous êtes inscrit sur le site de Tamis.\nPour ne plus rien recevoir : ${SITE}/desinscription`
</script>

<template>
  <div class="w page">
    <div class="tete une">
      <div>
        <h1>Messages</h1>
        <p class="muet">Ce que les visiteurs écrivent depuis la page Contact, ceux qui suivent les nouvelles, les questions à l'assistant et les erreurs du site. Un message est <mark>effacé au bout de 60 jours</mark>.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="lettre" accent="#ffffff" /></div>
    </div>

    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <div v-else-if="!messages" role="status"><span class="cache">Chargement des messages</span><div v-for="i in 3" :key="i" class="squelette attente" /></div>
    <template v-else>
      <div v-if="!messages.length" class="rien">
        <Inbox :size="40" :stroke-width="1.5" aria-hidden="true" />
        <h2>Aucun message en attente</h2>
        <p>Les messages envoyés depuis la <NuxtLink to="/contact">page Contact</NuxtLink> arrivent ici.</p>
      </div>
      <section v-else>
        <h2>{{ compter(messages.length, 'message') }} à lire</h2>
        <ul>
          <li v-for="m in messages" :key="m.id">
            <div><h3>{{ m.name }}</h3><p class="muet petit">{{ m.email }}, le {{ dateHeure(m.created_at) }}</p><p class="dit">{{ m.body }}</p></div>
            <div class="rang"><a class="btn principal" :href="repondre(m)"><Mail :size="20" :stroke-width="1.75" aria-hidden="true" />Répondre<span class="cache"> à {{ m.name }}</span></a><button class="btn" type="button" @click="ecarter(m)">Effacer<span class="cache"> le message de {{ m.name }}</span></button></div>
          </li>
        </ul>
      </section>
      <section class="nouvelles">
        <h2>{{ inscrits.length ? `${compter(inscrits.length, 'personne suit', 'personnes suivent')} les nouvelles` : 'Personne ne suit encore les nouvelles' }}</h2>
        <template v-if="inscrits.length">
          <p>Dans votre messagerie, collez les adresses dans le champ « Cci » : ainsi, personne ne voit celles des autres. Gardez le lien de désinscription en bas du message.</p>
          <div class="rang"><BoutonCopier :texte="inscrits.map(i => i.email).join(', ')" nom="Copier les adresses" /><BoutonCopier :texte="modele" nom="Copier le modèle de message" /></div>
          <details><summary>Voir les adresses</summary><ul class="adresses"><li v-for="i in inscrits" :key="i.email"><span>{{ i.email }}</span><span class="muet petit">depuis le {{ dateLongue(i.created_at) }}</span></li></ul></details>
        </template>
        <p v-else>Les visiteurs s'inscrivent en bas de chaque page. Leurs adresses apparaîtront ici.</p>
      </section>
      <QuestionsAssistant />
      <ErreursSite />
    </template>
    <ConfirmerAction ref="confirmation" :titre="`Effacer le message de ${vise?.name} ?`" texte="Son nom, son e-mail et son message disparaissent. Cette action est définitive." action="Effacer" :faire="effacer" />
  </div>
</template>

<style scoped>
.page { display: grid; gap: 40px; padding-block: clamp(32px, 5vw, 64px) 96px; }
.tete { display: grid; align-items: center; gap: 20px; }
.tete > div:first-child { display: grid; justify-items: start; gap: 18px; }
@media (min-width: 1000px) { .page { padding-top: 0; } .tete { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); padding-block: 24px 42px; } }
section { display: grid; gap: 14px; }
h2 { font-size: clamp(22px, 2vw, 30px); }
ul { margin: 0; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 14px 32px; align-items: start; padding-block: 20px; border-top: 1px solid var(--trait); text-align: left; }
p { overflow-wrap: anywhere; }
.dit { max-width: 72ch; margin-top: 8px; white-space: pre-line; text-align: left; hyphens: manual; }
.nouvelles { padding: clamp(20px, 3vw, 36px); border-radius: 18px; background: var(--brume); }
.nouvelles p { max-width: 68ch; }
.nouvelles .rang > * { background: var(--bouton); color: var(--sur-bouton); }
summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; }
.adresses li { padding-block: 10px; overflow-wrap: anywhere; }
.rien { display: grid; justify-items: start; gap: 16px; padding: clamp(28px, 5vw, 56px); border-radius: 18px; background: var(--brume); }
.rien svg { color: var(--action); }
.attente { height: 96px; margin-top: 12px; }
@media (max-width: 820px) { li { grid-template-columns: minmax(0, 1fr); } }
</style>
