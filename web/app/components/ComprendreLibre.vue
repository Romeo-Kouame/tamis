<script setup lang="ts">
/* Le créateur de graphiques : quatre choix et un titre. Tout tient dans l'adresse, qui se partage. */
import { ChartNoAxesColumn, ChartPie, ChartSpline, Link } from '@lucide/vue'

const { cube, etat, selection, filtres, fichier } = defineProps<{ cube: Cube, etat: EtatComprendre, selection: Choix, filtres: string[], fichier: string }>()
const emit = defineEmits<{ changer: [Partial<EtatComprendre>], vider: [] }>()
const ouvrir = useLignes()

const mesures = [EFFECTIF, ...cube.measures], axes = axesDe(cube)
const reglages = computed(() => lireReglages(cube, etat.g))
const trace = computed(() => tracer(cube, reglages.value, selection))
/* Un réglage devenu impossible, un camembert de moyennes par exemple, revient à une forme juste. */
const regler = (suite: Partial<Reglages>) => {
  const r = { ...reglages.value, ...suite }
  if (suite.axe && suite.axe === r.serie) r.serie = ''
  if (suite.axe && (suite.axe === 't') !== (reglages.value.axe === 't')) r.forme = suite.axe === 't' ? 'courbe' : 'barres'
  emit('changer', { g: ecrireReglages(lireReglages(cube, ecrireReglages(r))) })
}
const FORMES = { barres: { nom: 'Barres', icone: ChartNoAxesColumn }, courbe: { nom: 'Courbe', icone: ChartSpline }, parts: { nom: 'Parts', icone: ChartPie } }
const options = computed(() => formesDe(cube, reglages.value).map(id => ({ id, ...FORMES[id] })))
const forme = computed({ get: () => reglages.value.forme, set: f => regler({ forme: f }) })
const titre = computed(() => etat.gt || trace.value.titre)
const role = computed(() => ({ sum: 'Total', mean: 'Moyenne', rate: 'Part des lignes' })[trace.value.mesure.role])
const detail = computed(() => `${role.value}${trace.value.mesure.unit && trace.value.mesure.role !== 'rate' ? `, en ${trace.value.mesure.unit.toUpperCase()}` : ''}`)
const ecrire = (v: number) => ecrireMesure(trace.value.mesure, v)
const vide = computed(() => !trace.value.noms.length || trace.value.series.every(s => s.valeurs.every(v => !v)))
const cachees = computed(() => reglages.value.forme === 'parts' && regrouper(cube, reglages.value.mesure, reglages.value.axe, selection).size && [...regrouper(cube, reglages.value.mesure, reglages.value.axe, selection).values()].some(g => g.somme < 0))

/* La dernière période s'arrête en route : sans ce mot, son total bas passerait pour une chute. */
const enCours = computed(() => {
  const fin = cube.periods.length - 1, le = arretee(cube)
  return le && reglages.value.axe === 't' && trace.value.mesure.role === 'sum' && trace.value.places.at(-1)?.[0] === fin ? `Votre fichier s'arrête le ${dateLongue(le)} : la dernière période n'est pas complète.` : ''
})

const lignesDe = (k: number, s: number) => {
  const t = trace.value, nom = [t.noms[k], ...(t.serie ? [t.series[s]!.nom] : [])].join(', ')
  if (t.series[s]?.valeurs[k] != null) ouvrir?.({ titre: `${titreMesure(t.mesure)} : ${nom}`, volets: [{ nom, question: questionDe(cube, t.mesure, choixMarque(t, k, s, selection)) }] })
}
const affiche = (): Affiche => {
  const t = trace.value, somme = regrouper(cube, EFFECTIF.id, null, selection).get(null)?.lignes ?? 0
  return {
    forme: t.forme === 'barres' && t.axe.id === 't' ? 'colonnes' : t.forme, noms: t.noms, valeurs: t.series[0]?.valeurs ?? [], ...(t.serie ? { series: t.series, empile: empilable(t) && t.forme !== 'courbe' } : {}),
    ecrire: v => t.mesure.role === 'rate' ? enPourcent(v) : nombre(v), source: sourceDe(fichier, filtres, somme),
  }
}
const lien = ref('')
async function copier() {
  try {
    await navigator.clipboard.writeText(location.href)
    lien.value = 'Lien copié'
  }
  catch {
    lien.value = 'Copiez l\'adresse de la page'
  }
  setTimeout(() => lien.value = '', 3000)
}
</script>

<template>
  <ReponseComprendre phrase="Votre graphique, à votre façon." detail="Choisissez quoi mesurer et comment le découper. Le graphique suit." :filtres="filtres" @vider="emit('vider')">
    <template #choix>
      <label>Mesurer <select :value="reglages.mesure" @change="regler({ mesure: ($event.target as HTMLSelectElement).value })"><option v-for="m in mesures" :key="m.id" :value="m.id">{{ optionMesure(m) }}</option></select></label>
      <label>Par <select :value="reglages.axe" @change="regler({ axe: ($event.target as HTMLSelectElement).value })"><option v-for="a in axes" :key="a.id" :value="a.id">{{ a.nom }}</option></select></label>
      <label v-if="axes.length > 1">Découpé par <select :value="reglages.serie" @change="regler({ serie: ($event.target as HTMLSelectElement).value })"><option value="">Rien</option><template v-for="a in axes" :key="a.id"><option v-if="a.id !== 't' && a.id !== reglages.axe" :value="a.id">{{ a.nom }}</option></template></select></label>
      <ChoixForme v-if="options.length > 1" v-model="forme" class="forme" :options="options" nom="Forme du graphique" />
      <label class="titre">Titre <input type="text" maxlength="90" :value="etat.gt ?? ''" :placeholder="trace.titre" @change="emit('changer', { gt: ($event.target as HTMLInputElement).value.trim() || undefined })"></label>
    </template>
    <CadreGraphique
      balise="h3" :titre="titre" :detail="detail" :affiche="vide ? undefined : affiche"
      :entetes="[trace.axe.nom, ...trace.series.map(s => s.nom)]" :lignes="() => trace.noms.map((n, k) => [n, ...trace.series.map(s => s.valeurs[k] == null ? 'vide' : ecrire(s.valeurs[k]!))])"
    >
      <p v-if="vide" class="avis">Aucune donnée pour ce choix. Changez un réglage ou retirez les filtres.</p>
      <GrapheLibre v-else :key="`${reglages.axe}${reglages.forme}`" :trace="trace" :ecrire="ecrire" :cliquable="!!ouvrir" @ouvrir="lignesDe" />
      <p v-if="enCours" class="petit gauche note">{{ enCours }}</p>
      <p v-if="cachees" class="petit muet">Une part négative ne se dessine pas : elle manque ici.</p>
    </CadreGraphique>
    <button class="lien copier" type="button" @click="copier"><Link :size="18" :stroke-width="2" aria-hidden="true" /><span aria-live="polite">{{ lien || 'Copier le lien de ce graphique' }}</span></button>
  </ReponseComprendre>
</template>

<style scoped>
.titre { flex: 1 1 260px; }
.titre input { max-width: none; }
.gauche { text-align: left; }
.note { margin-top: 12px; }
.copier { justify-self: start; }
@media (max-width: 820px) { .forme { flex: 1 1 100%; } }
</style>
