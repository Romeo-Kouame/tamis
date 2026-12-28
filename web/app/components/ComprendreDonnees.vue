<script setup lang="ts">
/* Les questions que tout le monde se pose devant un fichier. Une phrase d'abord, puis le graphique qui la montre. */
import { CalendarDays, ChartNoAxesColumnIncreasing, MapPinned, PencilRuler, Scale, Split, Telescope } from '@lucide/vue'

const { cube, etat, selection, fichier, lignes } = defineProps<{ cube: Cube, etat: EtatComprendre, selection: Choix, fichier: string, lignes: number }>()
const emit = defineEmits<{ changer: [Partial<EtatComprendre>], vider: [] }>()

/* La carte ne se charge que s'il y a des colonnes à y chercher. */
const geo = shallowRef<Geo>(), attend = ref(!!cube.dimensions.length)
onMounted(async () => {
  if (attend.value) geo.value = (await import('~/data/cote-divoire.json').catch(() => undefined))?.default as unknown as Geo | undefined
  attend.value = false
})
const lieux = computed(() => geo.value ? cube.dimensions.flatMap((d) => {
  const r = reconnaitreLieux(geo.value!, d)
  return r ? [{ d, lieux: r }] : []
}) : [])

const questions = computed(() => [
  ...(cube.shares?.length ? [{ id: 'poids', nom: 'Qu\'est-ce qui pèse le plus\u00a0?', icone: Scale }] : []),
  ...(cube.dimensions.length ? [{ id: 'ecart', nom: 'D\'où vient la différence\u00a0?', icone: ChartNoAxesColumnIncreasing }] : []),
  ...(cube.breaks !== undefined && cube.period ? [{ id: 'rupture', nom: 'Quand est-ce que ça a changé\u00a0?', icone: Split }] : []),
  ...(cube.forecast?.measures.length ? [{ id: 'prevision', nom: 'Et ensuite\u00a0?', icone: Telescope }] : []),
  ...(cube.days ? [{ id: 'jours', nom: 'Quels jours marchent le mieux\u00a0?', icone: CalendarDays }] : []),
  ...(lieux.value.length ? [{ id: 'carte', nom: 'Où ça se passe\u00a0?', icone: MapPinned }] : []),
  ...(axesDe(cube).length ? [{ id: 'libre', nom: 'Mon propre graphique', icone: PencilRuler }] : []),
])
const ici = computed(() => questions.value.find(q => q.id === etat.c)?.id ?? (etat.c === 'carte' && attend.value ? 'attend' : questions.value[0]?.id))
const filtres = computed(() => direFiltres(cube, selection)), sansPeriode = computed(() => direFiltres(cube, selection, false))
const reponse = useTemplateRef('reponse')
async function choisir(c: string) {
  emit('changer', { c })
  await nextTick()
  // Sur un téléphone, la réponse est sous la liste : elle vient à l'écran.
  const r = reponse.value?.getBoundingClientRect()
  if (r && r.top > innerHeight * 0.6) reponse.value!.scrollIntoView({ block: 'start', behavior: calme() ? 'auto' : 'smooth' })
}
</script>

<template>
  <div class="comprendre">
    <nav class="questions" aria-label="Questions">
      <button v-for="q in questions" :key="q.id" type="button" :aria-current="ici === q.id ? 'true' : undefined" @click="choisir(q.id)"><component :is="q.icone" :size="22" :stroke-width="1.75" aria-hidden="true" />{{ q.nom }}</button>
    </nav>
    <div ref="reponse" class="cote">
      <div v-if="ici === 'attend'" class="squelette" />
      <ComprendrePoids v-else-if="ici === 'poids'" :cube="cube" :etat="etat" :filtres="filtres" :fichier="fichier" :lignes="lignes" @changer="e => emit('changer', e)" />
      <ComprendreEcart v-else-if="ici === 'ecart'" :cube="cube" :etat="etat" :selection="selection" :filtres="etat.entre === 'total' ? filtres : sansPeriode" @changer="e => emit('changer', e)" @vider="emit('vider')" />
      <ComprendreRuptures v-else-if="ici === 'rupture'" :cube="cube" :filtres="filtres" />
      <ComprendrePrevision v-else-if="ici === 'prevision'" :cube="cube" :etat="etat" :filtres="filtres" @changer="e => emit('changer', e)" />
      <ComprendreJours v-else-if="ici === 'jours'" :cube="cube" :etat="etat" :filtres="filtres" @changer="e => emit('changer', e)" />
      <ComprendreCarte v-else-if="ici === 'carte'" :cube="cube" :geo="geo!" :colonnes="lieux" :etat="etat" :selection="selection" :filtres="filtres" @changer="e => emit('changer', e)" @vider="emit('vider')" />
      <ComprendreLibre v-else-if="ici === 'libre'" :cube="cube" :etat="etat" :selection="selection" :filtres="filtres" :fichier="fichier" @changer="e => emit('changer', e)" @vider="emit('vider')" />
      <p v-else class="avis">Ce fichier n'a ni catégorie ni date : il n'y a rien à comparer ici.</p>
    </div>
  </div>
</template>

<style scoped>
.comprendre { display: grid; gap: 28px clamp(32px, 4vw, 64px); }
.questions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; align-content: start; }
.questions button { display: flex; align-items: center; gap: 12px; min-height: 60px; padding: 10px 14px; border: 0; border-radius: 14px; background: var(--brume); font-weight: 650; line-height: 1.25; text-align: left; cursor: pointer; transition: background .15s, color .15s; }
.questions button:hover { background: color-mix(in oklab, var(--action) 14%, var(--brume)); }
.questions [aria-current] { background: var(--action); color: var(--sur-action); }
.questions svg { flex: none; }
.cote { scroll-margin-top: calc(var(--nav) + var(--repere) + 16px); }
.squelette { height: 320px; }
@media (min-width: 1100px) {
  .comprendre { grid-template-columns: 250px minmax(0, 1fr); }
  .questions { grid-template-columns: minmax(0, 1fr); position: sticky; top: calc(var(--nav) + var(--repere) + 16px); }
  .questions button { min-height: 54px; }
}
@media (max-width: 480px) { .questions button { flex-direction: column; align-items: start; gap: 6px; font-size: 15px; } .questions button:last-child:nth-child(odd) { grid-column: 1 / -1; } }
</style>
