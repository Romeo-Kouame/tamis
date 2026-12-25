<script setup lang="ts">
/* Un texte calculé, où le nom du projet ressort en gras. Les textes écrits dans une page l'obtiennent à la construction. */
const { texte } = defineProps<{ texte: string }>()
</script>

<template>
  <span><template v-for="(m, i) in texte.split(/\b(Tamis)\b/)" :key="i"><b v-if="i % 2">{{ m }}</b><template v-else>{{ m }}</template></template></span>
</template>
