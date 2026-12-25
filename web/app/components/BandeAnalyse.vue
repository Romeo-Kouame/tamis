<script setup lang="ts">
/* La même bande suit une analyse : une case par étape faite, puis la qualité avant et après nettoyage. */
const { tache: t } = defineProps<{ tache: Tache }>()
const ETAPES = Object.keys(ETAPES_TACHE)
const faites = computed(() => {
  const i = ETAPES.indexOf(t.step)
  return t.status === 'queued' && (t.rows !== null || i > 0) ? i + 1 : i
})
</script>

<template>
  <span v-if="t.status === 'queued' || t.status === 'running'" class="bande etapes" role="img" :aria-label="`Étape ${Math.min(faites + 1, ETAPES.length)} sur ${ETAPES.length}`">
    <i v-for="(e, i) in ETAPES" :key="e" :class="{ faite: i < faites, cours: i === faites }" />
  </span>
  <span v-else-if="t.quality.after !== null" class="bande" aria-hidden="true">
    <i class="avant" :style="{ width: `${t.quality.before ?? 0}%` }" /><i class="apres" :style="{ '--de': (t.quality.before ?? 0) / (t.quality.after || 1), 'width': `${t.quality.after}%` }" />
  </span>
  <span v-else-if="t.quality.before !== null" class="bande" aria-hidden="true"><i class="avant" :style="{ width: `${t.quality.before}%` }" /></span>
</template>

<style scoped>
.bande { position: relative; display: block; height: 8px; border-radius: 4px; background: var(--trait); overflow: clip; }
.bande > i { position: absolute; inset: 0 auto 0 0; border-radius: 4px; }
.apres { background: var(--ok); transform-origin: left; animation: gagne .8s var(--sortie) .25s both; }
.avant { z-index: 1; background: var(--s1); }
.etapes { display: flex; gap: 3px; background: none; }
.etapes > i { position: static; flex: 1; background: var(--trait); transition: background .4s; }
.etapes .faite { background: var(--s1); }
.etapes .cours { background: color-mix(in oklab, var(--s1) 45%, var(--surface)); }
@keyframes gagne { from { transform: scaleX(var(--de)); } }
</style>
