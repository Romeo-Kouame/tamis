<script setup lang="ts">
/* Titre, unité et version en tableau, communs à tous les graphiques. */
const { titre, detail, entetes, lignes } = defineProps<{ titre: string, detail: string, entetes: [string, string], lignes: [string, string][] }>()
const tableau = ref(false)
const id = useId()
</script>

<template>
  <section class="cadre" :aria-labelledby="id">
    <div class="tete">
      <div>
        <h3 :id="id">{{ titre }}</h3>
        <p class="muet petit">{{ detail }}</p>
      </div>
      <button class="lien" type="button" :aria-pressed="tableau" @click="tableau = !tableau">{{ tableau ? 'Voir le graphique' : 'Voir en tableau' }}</button>
    </div>
    <div v-if="tableau" class="defile" tabindex="0" :aria-label="`Tableau : ${titre}`" role="region">
      <table>
        <thead><tr><th v-for="e in entetes" :key="e" scope="col">{{ e }}</th></tr></thead>
        <tbody><tr v-for="(l, i) in lignes" :key="i"><th scope="row">{{ l[0] }}</th><td class="num">{{ l[1] }}</td></tr></tbody>
      </table>
    </div>
    <slot v-else />
  </section>
</template>

<style scoped>
.cadre { border: 1px solid var(--trait); border-radius: 14px; background: var(--surface); padding: 20px; }
.tete { display: flex; justify-content: space-between; align-items: start; gap: 4px 16px; margin-bottom: 16px; }
h3 { font-size: 18px; line-height: 1.3; }
.lien { flex: none; }
.defile { max-height: 380px; overflow: auto; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 8px 4px; border-bottom: 1px solid var(--trait); text-align: left; font-weight: 400; }
thead th { font-weight: 600; position: sticky; top: 0; background: var(--surface); }
td, th:last-child { text-align: right; }
@media (max-width: 480px) { .cadre { padding: 16px 14px; } .tete { flex-wrap: wrap; } }
</style>
