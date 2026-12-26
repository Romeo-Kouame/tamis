<script setup lang="ts">
/* Un texte du moteur, où chaque mot du métier porte son explication. */
const { texte } = defineProps<{ texte: string }>()
</script>

<template>
  <span><template v-for="(m, i) in reperer(texte)" :key="i"><MotAide v-if="m.mot" :mot="m.mot">{{ m.texte }}</MotAide><TexteTamis v-else :texte="m.texte" /></template></span>
</template>
