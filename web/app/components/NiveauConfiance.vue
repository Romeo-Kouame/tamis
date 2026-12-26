<script setup lang="ts">
const { niveau } = defineProps<{ niveau: Niveau }>()
const pleins = computed(() => ({ high: 3, medium: 2, low: 1 })[niveau])
</script>

<template>
  <span class="niveau"><i v-for="i in 3" :key="i" :class="{ plein: i <= pleins }" /><MotAide mot="confiance">Confiance {{ NIVEAUX[niveau] }}</MotAide></span>
</template>

<style scoped>
.niveau { display: inline-flex; align-items: center; gap: 4px; font-size: 14px; font-weight: 600; }
i { width: 9px; height: 9px; border: 1.5px solid currentColor; border-radius: 50%; }
.plein { background: currentColor; }
i:last-of-type { margin-right: 6px; }
</style>
