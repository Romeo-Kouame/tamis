<script setup lang="ts">
const { lignes } = defineProps<{ lignes: readonly (readonly [string, string])[] }>()
</script>

<template>
  <dl><div v-for="[terme, sens] in lignes" :key="terme"><dt>{{ terme }}</dt><dd>{{ sens }}</dd></div></dl>
</template>

<style scoped>
div { display: grid; grid-template-columns: 170px minmax(0, 1fr); gap: 4px 24px; padding-block: 12px; border-top: 1px solid var(--trait); }
dt { font-weight: 600; overflow-wrap: anywhere; }
dd { max-width: 64ch; overflow-wrap: anywhere; }
@media (max-width: 600px) { div { grid-template-columns: minmax(0, 1fr); } }
</style>
