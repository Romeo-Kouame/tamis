<script setup lang="ts">
/* La balise dialog gère déjà le clavier : focus gardé à l'intérieur, Échap pour fermer. */
const { titre, verrou = false } = defineProps<{ titre: string, verrou?: boolean }>()
const emit = defineEmits<{ fermee: [] }>()
const boite = useTemplateRef('boite')
const id = useId()
defineExpose({ ouvrir: () => boite.value?.showModal(), fermer: () => boite.value?.close() })
</script>

<template>
  <dialog ref="boite" :aria-labelledby="id" @cancel="verrou && $event.preventDefault()" @close="emit('fermee')">
    <h2 :id="id">{{ titre }}</h2>
    <slot />
  </dialog>
</template>

<style scoped>
dialog { --marge: clamp(20px, 4vw, 32px); width: min(520px, calc(100vw - 32px)); max-height: calc(100svh - 32px); overflow: auto; padding: var(--marge); border: 0; border-radius: 18px; background: var(--surface); color: var(--encre); }
dialog[open] { display: grid; gap: 18px; animation: parait .24s var(--sortie); }
dialog::backdrop { background: #0b0d20a6; }
/* Dans une fenêtre basse, le contenu défile et les boutons restent en vue. */
dialog :deep(.fin) { position: sticky; bottom: calc(-1 * var(--marge)); z-index: 1; margin: -8px 0 calc(-1 * var(--marge)); padding: 14px 0 var(--marge); background: var(--surface); }
h2 { font-size: 26px; line-height: 1.15; overflow-wrap: anywhere; }
@keyframes parait { from { opacity: 0; transform: translateY(12px) scale(.98); } }
</style>
