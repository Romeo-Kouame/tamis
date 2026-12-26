<script setup lang="ts">
/* Une annonce à la fois, en haut du site. Fermée, elle ne revient pas ; la suivante s'affichera. */
const CLE = 'tamis-annonce'
const annonce = ref<Annonce | null>(null)
onMounted(async () => {
  const r = await $fetch<{ annonce: Annonce | null }>('/api/annonce', { retry: 0 }).catch(() => null)
  const a = r?.annonce
  // La réponse gardée par le réseau peut dater d'hier : l'heure du visiteur tranche.
  if (!a || Date.parse(a.ends_at) <= Date.now()) return
  try {
    if (localStorage.getItem(CLE) === a.id) return
  }
  catch { /* stockage refusé : l'annonce s'affiche */ }
  annonce.value = a
})
function fermer() {
  try {
    localStorage.setItem(CLE, annonce.value!.id)
  }
  catch { /* elle reviendra à la prochaine visite */ }
  annonce.value = null
}
</script>

<template>
  <Transition name="bandeau">
    <section v-if="annonce" class="bandeau" aria-label="Annonce"><div><BandeAnnonce :texte="annonce.text" :lien="annonce.link" fermable @fermer="fermer" /></div></section>
  </Transition>
</template>

<style scoped>
.bandeau { display: grid; grid-template-rows: 1fr; }
.bandeau > div { min-height: 0; overflow: hidden; }
.bandeau-enter-active, .bandeau-leave-active { transition: grid-template-rows .4s var(--sortie); }
.bandeau-enter-from, .bandeau-leave-to { grid-template-rows: 0fr; }
</style>
