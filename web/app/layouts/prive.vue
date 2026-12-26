<script setup lang="ts">
/* Pages privées : rien ne s'affiche avant que le serveur ait reconnu la session. Celles du propriétaire
   renvoient un compte à ses analyses ; de toute façon, le serveur lui refuserait leurs données. */
const compte = useCompte(), { appeler, patienter } = useApi()
const dort = ref(false), souci = ref('')
async function verifier() {
  souci.value = ''
  try {
    compte.value = await patienter(() => appeler<Compte>('me'), oui => dort.value = oui)
  }
  catch (e) {
    if (!(e instanceof ErreurApi && e.status === 401)) souci.value = texteErreur(e)
  }
}
onMounted(() => compte.value || verifier())
const route = useRoute()
const permis = computed(() => !!compte.value && (!route.meta.proprietaire || compte.value.kind === 'owner'))
watch(() => compte.value && !permis.value, (refuse) => {
  if (refuse) void navigateTo('/analyses', { replace: true })
}, { immediate: true })
</script>

<template>
  <div>
    <slot v-if="permis" />
    <div v-else class="w porte">
      <div v-if="souci" class="panne" role="alert">
        <h1>Tamis ne répond pas</h1>
        <p>{{ souci }}</p>
        <div class="rang">
          <button class="btn principal" type="button" @click="verifier">Réessayer</button>
          <NuxtLink class="btn" to="/demo">Voir la démo</NuxtLink>
        </div>
      </div>
      <template v-else>
        <p role="status">{{ dort ? 'Démarrage du serveur… Il s\'endort quand personne ne l\'utilise.' : 'Ouverture de votre espace…' }}</p>
        <div class="squelette" style="height: 54px; width: min(420px, 80%)" />
        <div v-for="i in 3" :key="i" class="squelette" style="height: 76px" />
      </template>
    </div>
  </div>
</template>

<style scoped>
.porte { display: grid; gap: 18px; padding-block: 48px; }
.panne { display: grid; justify-items: start; gap: 18px; }
</style>
