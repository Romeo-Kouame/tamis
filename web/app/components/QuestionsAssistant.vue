<script setup lang="ts">
/* Ce que valent les réponses de l'assistant, et les questions que des visiteurs ont choisi de transmettre. */
const { appeler } = useApi(), route = useRoute()
const bilan = ref<BilanAssistant>(), souci = ref('')
async function charger() {
  souci.value = ''
  try {
    bilan.value = await appeler<BilanAssistant>('assistant')
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
const titre = useTemplateRef('titre')
onMounted(async () => {
  await charger()
  if (route.hash === '#questions') titre.value?.scrollIntoView({ block: 'start' })
})
const RAISONS = { unknown: 'sans réponse', useless: 'réponse pas utile' }
/* De quoi demander la correction, comme pour une erreur du site. */
const demande = computed(() => `Des visiteurs de ${SITE} ont posé ces questions à l'assistant sans obtenir une bonne réponse. Complète ses fiches, puis mesure de nouveau la recherche.\n${bilan.value?.questions.map(q => `- ${q.question} (${RAISONS[q.reason]})`).join('\n')}`)
const occupe = ref('')
async function effacer(q: BilanAssistant['questions'][number]) {
  if (occupe.value) return
  occupe.value = q.id
  souci.value = ''
  try {
    await appeler(`open-questions/${q.id}`, { method: 'DELETE' })
    bilan.value!.questions = bilan.value!.questions.filter(x => x.id !== q.id)
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = ''
  }
}
const total = computed(() => bilan.value ? bilan.value.answered + bilan.value.unknown + bilan.value.passages : 0)
</script>

<template>
  <section>
    <h2 id="questions" ref="titre">Questions à l'assistant</h2>
    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <p v-if="!bilan && !souci" class="muet" role="status">Chargement des questions…</p>
    <template v-else-if="bilan">
      <p v-if="!total" class="muet">Personne n'a posé de question libre depuis {{ bilan.days }} jours.</p>
      <dl v-else>
        <div><dt>Questions en {{ bilan.days }} jours</dt><dd>{{ nombre(total) }}</dd></div>
        <div><dt>Avec une réponse de l'IA</dt><dd>{{ nombre(bilan.answered) }}</dd></div>
        <div><dt>Sans réponse connue</dt><dd>{{ nombre(bilan.unknown) }}</dd></div>
        <div v-if="bilan.passages"><dt>Pendant une panne de l'IA</dt><dd>{{ nombre(bilan.passages) }}</dd></div>
        <div><dt>Votes « Utile »</dt><dd>{{ nombre(bilan.useful) }}</dd></div>
        <div><dt>Votes « Pas utile »</dt><dd>{{ nombre(bilan.useless) }}</dd></div>
      </dl>
      <template v-if="bilan.weak.length">
        <h3>Textes à revoir</h3>
        <ul class="faibles"><li v-for="w in bilan.weak" :key="w.place + w.title"><strong>{{ w.title }}</strong><span class="muet petit">{{ w.place }}</span><span class="num">{{ compter(w.useless, 'vote « Pas utile »', 'votes « Pas utile »') }}, {{ compter(w.useful, 'vote « Utile »', 'votes « Utile »') }}</span></li></ul>
      </template>
      <h3>Transmises par des visiteurs</h3>
      <p v-if="!bilan.questions.length" class="muet">Aucune question transmise. Quand l'assistant ne sait pas répondre, il propose au visiteur de vous envoyer sa question.</p>
      <template v-else>
        <p class="muet">Tamis ne sait pas de qui elles viennent. Copiez la liste pour faire compléter les réponses, puis effacez-les. Elles disparaissent seules <mark>au bout de 60 jours</mark>.</p>
        <BoutonCopier class="btn" :texte="demande" nom="Copier la liste" />
        <ul class="recues"><li v-for="q in bilan.questions" :key="q.id"><div><p class="dite">{{ q.question }}</p><p class="muet petit">Le {{ dateHeure(q.created_at) }}, {{ RAISONS[q.reason] }}</p></div><button class="btn" type="button" :disabled="!!occupe" @click="effacer(q)">Effacer<span class="cache"> la question {{ q.question }}</span></button></li></ul>
      </template>
    </template>
  </section>
</template>

<style scoped>
section { display: grid; justify-items: start; gap: 14px; }
h2 { font-size: clamp(22px, 2vw, 30px); }
h3 { margin-top: 8px; font-size: 19px; }
p { max-width: 72ch; text-align: left; overflow-wrap: anywhere; }
dl { display: flex; flex-wrap: wrap; gap: 14px 36px; }
dl > div { display: grid; gap: 2px; }
dt { color: var(--gris); font-size: 15px; }
dd { font: 800 28px/1.1 var(--titres); letter-spacing: -.02em; }
ul { width: 100%; margin: 0; padding: 0; list-style: none; text-align: left; }
.faibles li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 16px; padding-block: 10px; border-top: 1px solid var(--trait); }
.faibles .num { margin-left: auto; }
.recues li { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 10px 32px; padding-block: 14px; border-top: 1px solid var(--trait); }
.dite { font-size: 18px; }
section > .copier { background: var(--bouton); color: var(--sur-bouton); }
</style>
