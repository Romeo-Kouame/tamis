<script setup lang="ts">
/* Un titre où « faut-il » et « dois-je » ne se coupent jamais au trait d'union. */
const { texte, balise = 'h1' } = defineProps<{ texte: string, balise?: 'h1' | 'h2' | 'span' }>()
const morceaux = computed(() => texte.split(/(\S*-\S*)/))
</script>

<template>
  <component :is="balise"><template v-for="(m, i) in morceaux" :key="i"><span v-if="i % 2" class="lie">{{ m }}</span><template v-else>{{ m }}</template></template></component>
</template>

<style scoped>
.lie { white-space: nowrap; }
</style>
