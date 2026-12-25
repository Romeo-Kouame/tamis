<script setup lang="ts">
const { titre, maj } = defineProps<{ titre: string, maj: string }>()
</script>

<template>
  <article class="w">
    <h1>{{ titre }}</h1>
    <p class="muet">Mise à jour : {{ maj }}</p>
    <slot />
  </article>
</template>

<style scoped>
article { display: grid; gap: 14px; justify-items: start; padding-block: clamp(36px, 6vw, 72px); }
article :deep(> *) { max-width: 68ch; }
article :deep(h2) { font-size: 24px; line-height: 1.2; margin-top: 22px; }
article :deep(ul) { margin: 0; padding-left: 20px; display: grid; gap: 8px; }
</style>
