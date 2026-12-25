<script setup lang="ts">
/* Un titre où « faut-il » et « dois-je » ne se coupent jamais au trait d'union. */
const { texte } = defineProps<{ texte: string }>()
const morceaux = computed(() => texte.split(/(\S*-\S*)/))
</script>

<template>
  <h1><template v-for="(m, i) in morceaux" :key="i"><span v-if="i % 2" class="lie">{{ m }}</span><template v-else>{{ m }}</template></template></h1>
</template>

<style scoped>
.lie { white-space: nowrap; }
</style>
