<script setup lang="ts">
/* Les vrais chiffres de l'analyse, à droite du titre. Affichés sur ordinateur seulement : la page les redonne plus bas. */
const { faits } = defineProps<{ faits: Fait[] }>()
</script>

<template>
  <dl class="faits">
    <div v-for="f in faits" :key="f.nom">
      <dt>{{ $t(f.nom) }}<span v-if="f.suite" class="muet">{{ $t(f.suite) }}</span></dt>
      <dd class="num"><NombreAnime :valeur="f.valeur" :ecrire="v => nombre(Math.round(v))" /></dd>
    </div>
  </dl>
</template>

<style scoped>
.faits > div { display: flex; flex-direction: column-reverse; justify-content: flex-end; gap: 10px; }
dd { font: 800 clamp(40px, 4vw, 72px)/.95 var(--titres); letter-spacing: -.03em; word-spacing: .1em; white-space: nowrap; }
dt { max-width: 15ch; line-height: 1.35; font-weight: 600; }
dt span { display: block; font-weight: 400; }
</style>
