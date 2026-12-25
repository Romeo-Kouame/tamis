<script setup lang="ts">
/* Titre, unité et version en tableau, communs à tous les graphiques. Les lignes du tableau ne sont écrites que s'il est ouvert. */
const { titre, detail, entetes, lignes, balise = 'h2' } = defineProps<{ balise?: 'h2' | 'h3', titre: string, detail: string, entetes: string[], lignes: () => string[][] }>()
const tableau = ref(false)
const id = useId()

/* Un graphique hors de l'écran attend d'être vu pour se construire. */
const racine = useTemplateRef('racine')
const attend = ref(false)
let oeil: IntersectionObserver | undefined
onMounted(() => {
  if (calme() || racine.value!.getBoundingClientRect().top < innerHeight * 0.9) return
  attend.value = true
  oeil = new IntersectionObserver(([e]) => {
    if (!e!.isIntersecting) return
    attend.value = false
    oeil!.disconnect()
  }, { rootMargin: '0px 0px -12% 0px' })
  oeil.observe(racine.value!)
})
onBeforeUnmount(() => oeil?.disconnect())
</script>

<template>
  <section ref="racine" class="cadre" :class="{ attend }" :aria-labelledby="id">
    <div class="tete">
      <div>
        <component :is="balise" :id="id" class="titre">{{ titre }}</component>
        <p class="muet petit">{{ detail }}</p>
      </div>
      <button class="lien" type="button" :aria-pressed="tableau" @click="tableau = !tableau">{{ tableau ? 'Voir le graphique' : 'Voir en tableau' }}</button>
    </div>
    <div v-if="tableau" class="defile" tabindex="0" :aria-label="`Tableau : ${titre}`" role="region">
      <table>
        <thead><tr><th v-for="e in entetes" :key="e" scope="col">{{ e }}</th></tr></thead>
        <tbody><tr v-for="(l, i) in lignes()" :key="i"><th scope="row">{{ l[0] }}</th><td v-for="(c, j) in l.slice(1)" :key="j" class="num">{{ c }}</td></tr></tbody>
      </table>
    </div>
    <div v-else class="graphe"><slot /></div>
  </section>
</template>

<style scoped>
.cadre { padding-top: 18px; border-top: 2px solid var(--encre); }
.titre + p { text-align: left; }
.tete { display: flex; justify-content: space-between; align-items: start; gap: 4px 16px; margin-bottom: 16px; }
.titre { font-size: 20px; font-weight: 700; line-height: 1.25; letter-spacing: -.01em; }
.lien { flex: none; }
.attend .graphe { opacity: 0; }
.attend .graphe, .attend .graphe :deep(*) { animation: none; }
.defile { max-height: 380px; overflow: auto; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 8px 4px 8px 16px; border-bottom: 1px solid var(--trait); text-align: right; font-weight: 400; white-space: nowrap; }
th:first-child { padding-left: 4px; text-align: left; white-space: normal; }
thead th { font-weight: 600; position: sticky; top: 0; background: var(--fond); }
@media (max-width: 480px) { .tete { flex-wrap: wrap; } }
</style>
