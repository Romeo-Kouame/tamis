<script setup lang="ts">
/* Un mot qui s'explique : quelques points dessous, et la bulle au survol. Un mot absent du lexique reste du texte. */
const { mot } = defineProps<{ mot: string }>()
</script>

<template>
  <button v-if="estMot(mot)" class="mot" type="button" :data-aide="mot"><slot /></button>
  <slot v-else />
</template>

<style scoped>
.mot { display: inline; padding: 0; border: 0; border-radius: 4px; background: none; color: inherit; font: inherit; letter-spacing: inherit; text-align: inherit; cursor: help; text-decoration: underline dotted color-mix(in oklab, currentColor 45%, transparent); text-decoration-thickness: 2px; text-underline-offset: .28em; transition: text-decoration-color .2s; user-select: text; }
.mot:hover { text-decoration-color: currentColor; }
</style>
