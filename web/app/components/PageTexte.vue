<script setup lang="ts">
const { titre, maj } = defineProps<{ titre: string, maj: string, forme: Forme }>()
</script>

<template>
  <article class="w">
    <header class="une">
      <div class="mots">
        <h1>{{ titre }}</h1>
        <p class="muet">Mise à jour : {{ maj }}</p>
      </div>
      <div class="dessin"><SculptureGrains :forme="forme" /></div>
    </header>
    <slot />
  </article>
</template>

<style scoped>
article { display: grid; gap: 14px; justify-items: start; padding-block: clamp(36px, 6vw, 72px); }
article :deep(> *) { max-width: 68ch; }
article :deep(h2) { font-size: 24px; line-height: 1.2; margin-top: 22px; }
header, .mots { display: grid; gap: 14px; }
header { justify-self: stretch; }
article > header { max-width: none; }
/* Sur ordinateur, les titres font la marge de gauche et le texte se lit à droite. */
@media (min-width: 1000px) {
  article { grid-template-columns: minmax(0, 1fr) minmax(0, 72ch); gap: 18px clamp(48px, 6vw, 120px); padding-top: 0; }
  article > .une { grid-column: 1 / -1; justify-self: stretch; max-width: none; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; padding-block: 24px 42px; margin-bottom: 32px; }
  article :deep(> *) { grid-column: 2; max-width: none; }
  article :deep(> h2) { grid-column: 1; font-size: clamp(24px, 2vw, 32px); margin-top: 28px; max-width: 18ch; grid-row: span 2; }
  article :deep(> h2 + *) { margin-top: 30px; }
}
article :deep(ul) { margin: 0; padding-left: 20px; display: grid; gap: 8px; }
</style>
