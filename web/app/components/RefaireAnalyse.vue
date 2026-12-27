<script setup lang="ts">
/* Changer d'avis après coup : les réponses d'avant sont déjà placées, seules celles qu'on touche changent. */
import { ArrowLeft } from '@lucide/vue'

const { resultat, apercu, corrections, occupe, faites, essayer } = defineProps<{ resultat: Resultat, apercu: Apercu, corrections: Correction[], occupe: boolean, faites: number, essayer: (f: Formule[]) => Promise<FormuleEssayee[]> }>()
const emit = defineEmits<{ refaire: [{ corrections: Reponses, computed: Formule[] }], fermer: [] }>()
const MAX = 10
const modele: Modele = {
  id: '', file_name: resultat.source.name, updated_at: '', columns: {}, sensitive: [],
  corrections: Object.fromEntries(resultat.corrections.journal.filter(j => j.status !== 'not_answered').map(j => [j.id, { accept: j.status === 'applied', method: j.method ?? null }])),
}
const calculees = ref<Formule[]>(resultat.columns.filter(c => c.formula).map(c => ({ name: c.name, formula: c.formula!, total: c.total ?? null })))
const colonnes = computed(() => resultat.columns.filter(c => !c.formula).map(c => ({ name: c.name, type: c.type ?? apercu.columns.find(x => x.name === c.name)?.type ?? 'text' as const })))
const reste = computed(() => MAX - faites)
const titre = useTemplateRef('titre')
onMounted(() => titre.value?.focus({ preventScroll: true }))
</script>

<template>
  <section class="refaire" aria-labelledby="titre-refaire">
    <div class="tete">
      <button class="lien" type="button" @click="emit('fermer')"><ArrowLeft :size="19" :stroke-width="2" aria-hidden="true" />Revenir au résultat</button>
      <h2 id="titre-refaire" ref="titre" tabindex="-1">Que voulez-vous changer&nbsp;?</h2>
      <p>Vos réponses d'avant sont déjà placées. Changez-en une, ou ajoutez une colonne : <b>Tamis</b> refait les calculs à partir de votre fichier d'origine, sans que vous ayez à le renvoyer. {{ reste > 0 ? `Cela ne compte pas dans vos analyses du jour. Encore ${compter(reste, 'fois', 'fois')} possible${reste > 1 ? 's' : ''} pour ce fichier.` : 'Ce fichier a déjà été refait dix fois : renvoyez-le pour continuer.' }}</p>
    </div>
    <template v-if="reste > 0">
      <ColonnesCalculees v-model="calculees" :colonnes="colonnes" :essayer="essayer" />
      <ListeCorrections :corrections="corrections" :colonnes="apercu.columns.map(c => c.name)" :modele="modele" :occupe="occupe" action="Refaire l'analyse" @appliquer="r => emit('refaire', { corrections: r, computed: calculees })" />
    </template>
  </section>
</template>

<style scoped>
.refaire, .tete { display: grid; gap: 32px; }
.tete { justify-items: start; gap: 14px; }
.tete p { max-width: 74ch; text-align: left; }
h2 { font-size: clamp(26px, 3vw, 38px); outline: none; }
</style>
