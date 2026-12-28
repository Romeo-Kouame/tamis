<script setup lang="ts">
/* Titre, unité et version en tableau, communs à tous les graphiques. Les lignes du tableau ne sont écrites que s'il est ouvert. */
const { titre, detail, entetes, lignes, affiche = undefined, balise = 'h2', ouvrir = undefined } = defineProps<{ /** Ouvre les lignes derrière une ligne du tableau. */ ouvrir?: (rang: number) => void, balise?: 'h2' | 'h3', titre: string, detail: string, entetes: string[], lignes: () => string[][], affiche?: () => Affiche }>()
const tableau = ref(false)
const image = ref<'' | 'encours' | 'faite' | 'echec'>('')
let minuteur: ReturnType<typeof setTimeout> | undefined
async function enregistrer() {
  if (image.value === 'encours') return
  clearTimeout(minuteur)
  image.value = 'encours'
  try {
    await telechargerAffiche(titre, detail, affiche!())
    image.value = 'faite'
  }
  catch {
    image.value = 'echec'
  }
  minuteur = setTimeout(() => image.value = '', 3000)
}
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
onBeforeUnmount(() => {
  oeil?.disconnect()
  clearTimeout(minuteur)
})
</script>

<template>
  <section ref="racine" class="cadre" :class="{ attend }" :aria-labelledby="id">
    <div class="tete">
      <div>
        <component :is="balise" :id="id" class="titre">{{ titre }}</component>
        <p class="muet petit">{{ detail }}</p>
      </div>
      <div class="outils">
        <button v-if="affiche && !tableau" class="lien" type="button" @click="enregistrer"><span aria-live="polite">{{ image === 'faite' ? $t('Image enregistrée') : image === 'echec' ? $t('Échec, réessayez') : $t('Image') }}</span><span class="cache"> : {{ titre }}</span></button>
        <button class="lien" type="button" :aria-pressed="tableau" @click="tableau = !tableau">{{ tableau ? $t('Voir le graphique') : $t('Voir en tableau') }}</button>
      </div>
    </div>
    <CadreTableau v-if="tableau" :nom="$t('Tableau : {titre}', { titre })" hauteur="440px">
      <table>
        <thead><tr><th v-for="(e, i) in entetes" :key="e" scope="col" :class="{ num: i }">{{ e }}</th></tr></thead>
        <tbody><tr v-for="(l, i) in lignes()" :key="i"><th scope="row"><button v-if="ouvrir" class="lien" type="button" :aria-label="`${l[0]} : ${$t('voir les lignes')}`" @click="ouvrir(i)">{{ l[0] }}</button><template v-else>{{ l[0] }}</template></th><td v-for="(c, j) in l.slice(1)" :key="j" class="num">{{ c }}</td></tr></tbody>
      </table>
    </CadreTableau>
    <div v-else class="graphe"><slot /></div>
  </section>
</template>

<style scoped>
.cadre { padding-top: 18px; border-top: 2px solid var(--encre); }
.titre + p { text-align: left; }
.tete { display: flex; justify-content: space-between; align-items: start; gap: 4px 16px; margin-bottom: 16px; }
.titre { font-size: 20px; font-weight: 700; line-height: 1.25; letter-spacing: -.01em; }
.outils { display: flex; flex: none; flex-wrap: wrap; justify-content: end; gap: 0 18px; }
.outils .lien { flex: none; }
.attend .graphe { opacity: 0; }
.attend .graphe, .attend .graphe :deep(*) { animation: none; }
@media (max-width: 480px) { .tete { flex-wrap: wrap; } .outils { justify-content: start; } }
</style>
