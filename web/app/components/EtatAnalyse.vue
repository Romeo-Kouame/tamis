<script setup lang="ts">
import { CircleCheck, CircleHelp, CircleX, Clock, LoaderCircle, Trash } from '@lucide/vue'

const { tache: t } = defineProps<{ tache: Tache }>()
const vu = computed(() => ({
  queued: { nom: t.position ? `En attente, place ${t.position}` : 'En attente', icone: Clock },
  running: { nom: ETAPES_TACHE[t.step], icone: LoaderCircle },
  awaiting_review: { nom: 'Votre réponse est attendue', icone: CircleHelp },
  completed: { nom: 'Terminée', icone: CircleCheck },
  failed: { nom: 'Échec', icone: CircleX },
  expired: { nom: 'Expirée', icone: Trash },
})[t.status])
</script>

<template>
  <span class="etat" :class="t.status"><component :is="vu.icone" :size="20" :stroke-width="1.75" aria-hidden="true" />{{ vu.nom }}</span>
</template>

<style scoped>
.etat { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; }
.etat svg { flex: none; }
.queued, .expired { color: var(--gris); }
.running { color: var(--action); }
.running svg { animation: tourne 1.1s linear infinite; }
.awaiting_review { color: var(--att); }
.completed { color: var(--ok); }
.failed { color: var(--err); }
@keyframes tourne { to { transform: rotate(1turn); } }
</style>
