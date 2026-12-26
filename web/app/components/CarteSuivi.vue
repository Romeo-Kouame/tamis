<script setup lang="ts">
/* Une décision suivie : ce qui a été décidé, ce que dit le dernier fichier, et le chemin parcouru. */
import { Clock, Minus, TrendingDown, TrendingUp } from '@lucide/vue'

const { suivi, balise = 'h3' } = defineProps<{ suivi: Suivi, balise?: 'h2' | 'h3' }>()
const derniere = computed(() => suivi.checks.at(-1))
const ton = computed(() => derniere.value ? tonDe(derniere.value) : 'neutre')
const points = computed(() => pointsDe(suivi))
const icone = computed(() => {
  const m = derniere.value
  if (!m || m.state === 'early') return Clock
  return m.after === null || (m.state !== 'better' && m.state !== 'worse') ? Minus : m.after > m.before ? TrendingUp : TrendingDown
})
</script>

<template>
  <article :class="ton">
    <div class="texte">
      <component :is="balise" class="note">{{ suivi.note }}</component>
      <p class="muet petit">Pour «&nbsp;{{ suivi.segment }}&nbsp;», à partir du {{ dateLongue(`${suivi.since}T12:00:00`) }}. Constat de départ&nbsp;: «&nbsp;{{ suivi.title }}&nbsp;».</p>
      <p class="etat"><component :is="icone" :size="22" :stroke-width="2.25" aria-hidden="true" /><strong>{{ derniere?.title ?? 'En attente d\'un fichier plus récent' }}</strong></p>
      <template v-if="derniere">
        <p>{{ derniere.text }}</p>
        <p v-for="n in derniere.notes" :key="n" class="muet"><TexteTamis :texte="n" /></p>
      </template>
      <p v-else>Chiffre de départ : <strong>{{ suivi.text }}</strong>. Analysez un fichier plus récent, avec les mêmes colonnes : la mesure se fera toute seule.</p>
    </div>
    <GrapheSuivi v-if="points.length > 1" :points="points" :segment="suivi.segment" />
    <div v-if="$slots.default" class="suite"><slot /></div>
  </article>
</template>

<style scoped>
article { display: grid; gap: 24px 48px; padding: clamp(20px, 3vw, 36px); border-radius: 18px; background: var(--surface); box-shadow: inset 0 0 0 1px var(--trait); }
.texte { display: grid; align-content: start; justify-items: start; gap: 10px; min-width: 0; }
.note { font-size: clamp(20px, 2vw, 26px); line-height: 1.2; overflow-wrap: anywhere; }
p { max-width: 64ch; overflow-wrap: anywhere; }
.etat { display: inline-flex; align-items: center; gap: 10px; margin-top: 6px; padding: 8px 14px; border-radius: 10px; background: var(--brume); font-size: 18px; text-align: left; }
.etat svg { flex: none; }
.bon .etat { background: var(--ok-f); color: var(--ok); }
.mauvais .etat { background: var(--err-f); color: var(--err); }
.suite { display: grid; justify-items: start; gap: 12px; min-width: 0; }
@media (min-width: 900px) { article:has(figure) { grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); align-items: center; } .suite { grid-column: 1 / -1; } }
</style>
