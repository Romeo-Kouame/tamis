<script setup lang="ts">
/* À l'ouverture d'un résultat, les décisions déjà suivies sont mesurées avec ce fichier. Rien ne s'affiche s'il n'en parle pas. */
const { analyse } = defineProps<{ analyse: string }>()
const { appeler } = useApi(), { charger } = useSuivis()
const mesurees = shallowRef<Suivi[]>([]), souci = ref('')
async function mesurer() {
  souci.value = ''
  try {
    mesurees.value = propre<Suivi[]>(await appeler(`jobs/${analyse}/followups`, { method: 'POST', body: {} }))
    await charger()
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
onMounted(mesurer)
</script>

<template>
  <p v-if="souci" class="avis bas" role="alert">Vos décisions suivies n'ont pas pu être mesurées. {{ souci }} <button class="lien" type="button" @click="mesurer">Réessayer</button></p>
  <section v-else-if="mesurees.length" aria-labelledby="titre-suivis">
    <div class="tete"><h2 id="titre-suivis">{{ mesurees.length > 1 ? 'Vos décisions' : 'Votre décision' }} <span>{{ mesurees.length > 1 ? 'ont-elles' : 'a-t-elle' }}</span> marché ?</h2><NuxtLink class="lien" to="/suivi">Toutes mes décisions suivies</NuxtLink></div>
    <CarteSuivi v-for="s in mesurees" :key="s.id" :suivi="s" />
  </section>
</template>

<style scoped>
section { display: grid; gap: 16px; padding-block: 28px 20px; }
.tete { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 24px; }
h2 span { white-space: nowrap; }
h2 { font-size: clamp(24px, 3vw, 34px); }
.bas { margin-top: 20px; }
</style>
