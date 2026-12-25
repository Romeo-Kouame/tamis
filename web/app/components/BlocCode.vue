<script setup lang="ts">
const { code, titre } = defineProps<{ code: string, titre: string }>()
</script>

<template>
  <figure>
    <figcaption>{{ titre }}<BoutonCopier :texte="code" /></figcaption>
    <pre tabindex="0" :aria-label="titre"><code>{{ code }}</code></pre>
  </figure>
</template>

<style scoped>
figure { margin: 0; overflow: hidden; border-radius: 14px; background: #14173a; color: #eef0ff; }
figcaption { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 4px 8px 4px 20px; background: #1f2452; font-size: 15px; font-weight: 600; }
pre { margin: 0; padding: 18px 20px; overflow-x: auto; font: 15px/1.6 var(--mono); tab-size: 2; }
figure :focus-visible { outline-color: #fff; outline-offset: -4px; }
</style>
