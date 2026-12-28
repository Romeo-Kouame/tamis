<script setup lang="ts">
/* Et ensuite ? Une valeur probable et sa marge, ou la raison pour laquelle Tamis préfère se taire. */
const { cube, etat, filtres } = defineProps<{ cube: Cube, etat: EtatComprendre, filtres: string[] }>()
const emit = defineEmits<{ changer: [Partial<EtatComprendre>] }>()
const p = computed(() => cube.forecast!)
const m = computed(() => mesurePrevue(p.value, etat.m))
const lu = computed(() => direPrevision(p.value, m.value))
const PAR: Record<string, string> = { day: 'par jour', week: 'par semaine', month: 'par mois', year: 'par an' }
const nom = computed(() => `${titreMesure(m.value)} ${PAR[p.value.unit]}`)
const lignes = () => [
  ...p.value.starts.map((d, i) => [periode(d, p.value.unit), m.value.series[i] == null ? 'vide' : ecrireMesure(m.value, m.value.series[i]!), '', '']),
  ...lu.value.points.map(x => [`${x.quand} (prévu)`, x.valeur, x.bas, x.haut]),
]
</script>

<template>
  <ReponseComprendre :phrase="lu.phrase" :detail="lu.detail" :filtres="filtres" entier>
    <template v-if="p.measures.length > 1" #choix>
      <label>Prévoir <select :value="m.id" @change="emit('changer', { m: ($event.target as HTMLSelectElement).value })"><option v-for="x in p.measures" :key="x.id" :value="x.id">{{ optionMesure(x) }}</option></select></label>
    </template>
    <ul v-if="lu.points.length > 1 && lu.points.length <= 4" class="points">
      <li v-for="x in lu.points" :key="x.quand"><span>{{ x.quand }}</span><strong class="num">{{ x.valeur }}</strong><span class="muet petit num">de {{ x.bas }} à {{ x.haut }}</span></li>
    </ul>
    <CadreGraphique balise="h3" :titre="nom" :detail="lu.points.length ? 'Le passé, puis la suite probable' : 'Le passé, sans prévision'" :entetes="['Période', titreMesure(m), 'Au plus bas', 'Au plus haut']" :lignes="lignes">
      <GraphePrevision :key="m.id" :series="m.series" :debuts="p.starts" :suite="m.points ? p.ahead : []" :points="m.points ?? []" :unite="p.unit" :depuis-zero="m.role !== 'mean'" :part="m.role === 'rate'" :ecrire="v => ecrireMesure(m, m.role === 'rate' ? v : arrondir(v))" />
    </CadreGraphique>
    <div v-if="lu.points.length" class="avis">
      <p>Une prévision suppose que rien de nouveau n'arrive. Elle ne sait rien d'une promotion, d'un concurrent ou d'une panne : c'est à vous de la corriger.</p>
      <p v-if="p.started" class="petit">Votre fichier s'arrête au milieu de cette première période : la prévision vaut pour la période entière.</p>
    </div>
  </ReponseComprendre>
</template>

<style scoped>
.points { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px 28px; margin: 0; padding: 0; list-style: none; }
.points li { display: grid; gap: 2px; padding-left: 14px; border-left: 3px solid var(--s2); text-align: left; }
.points strong { font: 800 clamp(20px, 1.9vw, 27px)/1.15 var(--titres); letter-spacing: -.02em; }
.avis { display: grid; gap: 6px; }
.avis p { text-align: left; }
</style>
