<script setup lang="ts">
/* Les changements qui durent. Tamis dit quand, jamais pourquoi : la cause n'est pas dans le fichier. */
import { TrendingDown, TrendingUp } from '@lucide/vue'

const { cube, filtres } = defineProps<{ cube: Cube, filtres: string[] }>()
const ouvrir = useLignes()
const b = computed(() => cube.breaks ?? null)
const PREMIERES = 3
const tout = ref(false)
const montrees = computed(() => (b.value?.found ?? []).slice(0, tout.value ? undefined : PREMIERES).map(r => ({ r, ...direRupture(r, b.value!) })))
const phrase = computed(() => {
  const n = b.value?.found.length ?? 0
  if (!b.value) return 'Pas encore assez de recul pour le dire.'
  return n ? `${compter(n, 'changement')} net${n > 1 ? 's' : ''} et durable${n > 1 ? 's' : ''} dans vos données.` : 'Rien n\'a changé de niveau pour de bon.'
})
const UNITES: Record<string, [string, string]> = { day: ['jour', 'jours'], week: ['semaine', 'semaines'], month: ['mois', 'mois'], year: ['an', 'ans'] }
const detail = computed(() => {
  if (!b.value) return 'Un changement durable se voit sur au moins seize périodes entières. Revenez avec un fichier qui couvre plus de temps.'
  const duree = compter(b.value.starts.length, ...UNITES[b.value.unit] ?? ['période', 'périodes'] as [string, string])
  return b.value.found.length
    ? 'Tamis trouve le moment, pas la raison : un prix, un concurrent, une panne… Cherchez ce qui s\'est passé chez vous à cette date.'
    : `Tamis a regardé ${compter(b.value.tests, 'courbe')} sur ${duree}. Les hausses et les baisses y restent dans la variation ordinaire, ou suivent une pente régulière.`
})
const suivre = (r: Rupture) => {
  const filters = r.dimension ? { [r.dimension.id]: [r.value] } : {}, au = b.value!.starts[r.at]!
  ouvrir?.({ titre: direRupture(r, b.value!).titre, volets: [{ nom: 'Avant', question: { measure: r.measure.id, filters, to_day: ajouterJours(au, -1) } }, { nom: 'Après', question: { measure: r.measure.id, filters, from_day: au } }] })
}
const lignes = (s: (number | null)[], m: Mesure) => () => s.map((v, i) => [periode(b.value!.starts[i]!, b.value!.unit), v === null ? 'vide' : ecrireMesure(m, v)])
const PAR = { day: 'par jour', week: 'par semaine', month: 'par mois', year: 'par an' } as Record<string, string>
</script>

<template>
  <ReponseComprendre :phrase="phrase" :detail="detail" :filtres="filtres" entier>
    <div v-if="b" class="liste">
      <CadreGraphique
        v-for="x in montrees" :key="`${x.r.measure.id}${x.r.dimension?.id}${x.r.value}`" balise="h3" :titre="x.titre" :detail="`${x.r.measure.role === 'sum' ? 'Total' : 'Moyenne'} ${PAR[b.unit]}. Les traits épais sont les niveaux avant et après.`"
        :entetes="['Période', titreMesure(x.r.measure)]" :lignes="lignes(x.r.series, x.r.measure)"
      >
        <p class="dit"><component :is="x.sens === 'hausse' ? TrendingUp : TrendingDown" :size="24" :stroke-width="2" aria-hidden="true" /><strong>{{ x.phrase }}</strong></p>
        <GrapheRupture :series="x.r.series" :debuts="b.starts" :unite="b.unit" :au="x.r.at" :avant="x.r.before" :apres="x.r.after" :depuis-zero="x.r.measure.role !== 'mean'" :ecrire="v => ecrireMesure(x.r.measure, v)" />
        <button v-if="ouvrir" class="lien" type="button" @click="suivre(x.r)">Voir les lignes<span class="cache"> : {{ x.titre }}</span></button>
      </CadreGraphique>
      <button v-if="montrees.length < b.found.length" class="btn" type="button" @click="tout = true">Voir les {{ b.found.length - montrees.length }} autres</button>
      <CadreGraphique v-if="!b.found.length" balise="h3" :titre="`${titreMesure(b.main.measure)} ${PAR[b.unit]}`" detail="La courbe principale, sans rupture" :entetes="['Période', titreMesure(b.main.measure)]" :lignes="lignes(b.main.series, b.main.measure)">
        <GrapheRupture :series="b.main.series" :debuts="b.starts" :unite="b.unit" :depuis-zero="b.main.measure.role !== 'mean'" :ecrire="v => ecrireMesure(b!.main.measure, v)" />
      </CadreGraphique>
    </div>
  </ReponseComprendre>
</template>

<style scoped>
.liste { display: grid; gap: 40px; }
.liste > .btn { justify-self: start; }
.dit { display: flex; gap: 12px; align-items: start; margin-bottom: 14px; font-size: 18px; text-align: left; }
.dit svg { flex: none; margin-top: 2px; color: var(--action); }
</style>
