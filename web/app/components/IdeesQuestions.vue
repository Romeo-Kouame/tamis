<script setup lang="ts">
/* Des questions à reprendre d'un clic : celles du fichier choisi, ou, avant, celles de votre activité. */
import { GraduationCap, HandHeart, Store } from '@lucide/vue'

const { idees } = defineProps<{ idees: string[] }>()
const question = defineModel<string>({ required: true })
const metier = ref<Metier>('commerce')
const METIERS = [{ id: 'commerce' as const, nom: 'Commerce', icone: Store }, { id: 'etudes' as const, nom: 'Études', icone: GraduationCap }, { id: 'association' as const, nom: 'Association', icone: HandHeart }]
const liste = computed(() => idees.length ? idees : QUESTIONS[metier.value])
</script>

<template>
  <div class="idees">
    <p id="titre-idees"><strong>{{ idees.length ? 'D\'après votre fichier, vous pourriez demander' : 'Des idées selon votre activité' }}</strong></p>
    <ChoixForme v-if="!idees.length" v-model="metier" :options="METIERS" nom="Votre activité" />
    <ul aria-labelledby="titre-idees"><li v-for="i in liste" :key="i"><button class="lien" type="button" :aria-pressed="question === i" @click="question = i">{{ lier(i) }}</button></li></ul>
  </div>
</template>

<style scoped>
.idees { display: grid; justify-items: start; gap: 10px; margin-top: 16px; }
#titre-idees { text-align: left; }
ul { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; padding: 0; list-style: none; }
li { animation: vient .4s var(--sortie) backwards; }
@keyframes vient { from { opacity: 0; transform: translateY(10px); } }
.lien { padding-block: 8px; text-align: left; }
[aria-pressed="true"].lien { background: var(--action); color: var(--sur-action); }
</style>
