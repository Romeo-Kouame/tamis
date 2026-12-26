<script setup lang="ts">
/* Ce qui a planté dans le navigateur des visiteurs, une ligne par erreur différente. */
const { appeler } = useApi(), route = useRoute()
const erreurs = ref<ErreurSite[]>(), souci = ref('')
async function charger() {
  souci.value = ''
  try {
    erreurs.value = await appeler<ErreurSite[]>('browser-errors')
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
/* Venu du tableau de bord : cette partie n'existe qu'après le chargement de la page. */
const titre = useTemplateRef('titre')
onMounted(async () => {
  await charger()
  if (route.hash === '#erreurs') titre.value?.scrollIntoView({ block: 'start' })
})
/* De quoi demander la correction sans rien avoir à comprendre. */
const detail = (e: ErreurSite) => `Une erreur est survenue sur ${SITE}. Trouve la cause et corrige-la.\nMessage : ${e.message}\nPage : ${e.page}\n${e.place ? `Composant : ${e.place}\n` : ''}Navigateur : ${e.browser}\nVue ${e.times} fois, du ${dateHeure(e.first_seen)} au ${dateHeure(e.last_seen)}.`
const occupe = ref('')
async function effacer(e: ErreurSite) {
  if (occupe.value) return
  occupe.value = e.id
  souci.value = ''
  try {
    await appeler(`browser-errors/${e.id}`, { method: 'DELETE' })
    erreurs.value = erreurs.value!.filter(x => x.id !== e.id)
  }
  catch (x) {
    souci.value = texteErreur(x)
  }
  finally {
    occupe.value = ''
  }
}
</script>

<template>
  <section>
    <h2 id="erreurs" ref="titre">Erreurs du site</h2>
    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <p v-if="!erreurs && !souci" class="muet" role="status">Chargement des erreurs…</p>
    <p v-else-if="erreurs && !erreurs.length" class="muet">Aucune erreur signalée. Si la page d'un visiteur plante, vous le verrez ici, et un e-mail vous préviendra la nuit suivante.</p>
    <template v-else-if="erreurs">
      <p class="muet">Une ligne par erreur différente. Tamis ne sait pas chez qui elle est arrivée. Copiez le détail pour la faire corriger, puis effacez-la : <mark>si elle revient, vous serez prévenu</mark>.</p>
      <ul>
        <li v-for="e in erreurs" :key="e.id">
          <div><h3><code>{{ e.message }}</code></h3><p class="muet petit">{{ compter(e.times, 'fois', 'fois') }} sur {{ e.page }}, la dernière le {{ dateHeure(e.last_seen) }} avec {{ e.browser }}</p></div>
          <div class="rang"><BoutonCopier class="btn" :texte="detail(e)" nom="Copier le détail" /><button class="btn" type="button" :disabled="!!occupe" @click="effacer(e)">Effacer<span class="cache"> l'erreur {{ e.message }}</span></button></div>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
section { display: grid; gap: 14px; }
h2 { font-size: clamp(22px, 2vw, 30px); }
h3 { font-size: 17px; line-height: 1.4; }
code { font-family: var(--mono); overflow-wrap: anywhere; }
ul { margin: 0; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 14px 32px; align-items: start; padding-block: 20px; border-top: 1px solid var(--trait); text-align: left; }
.rang > .copier { background: var(--bouton); color: var(--sur-bouton); }
p { max-width: 72ch; overflow-wrap: anywhere; }
@media (max-width: 820px) { li { grid-template-columns: minmax(0, 1fr); } }
</style>
