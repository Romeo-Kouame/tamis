<script setup lang="ts">
/* Un mot qui s'explique : quelques points dessous, et la bulle au survol. Un mot absent du lexique reste du texte.
   En pastille, il se voit de loin : c'est une question à laquelle la bulle répond. */
import { Lightbulb } from '@lucide/vue'

const { mot, pastille = false } = defineProps<{ mot: string, pastille?: boolean }>()
</script>

<template>
  <button v-if="estMot(mot)" class="mot" :class="{ pastille }" type="button" :data-aide="mot"><Lightbulb v-if="pastille" :size="17" :stroke-width="2" aria-hidden="true" /><slot /></button>
  <slot v-else />
</template>

<style scoped>
.mot { display: inline; padding: 0; border: 0; border-radius: 4px; background: none; color: inherit; font: inherit; letter-spacing: inherit; text-align: inherit; cursor: help; text-decoration: underline dotted color-mix(in oklab, currentColor 45%, transparent); text-decoration-thickness: 2px; text-underline-offset: .28em; transition: text-decoration-color .2s; user-select: text; }
.mot:hover { text-decoration-color: currentColor; }
.pastille { display: inline-flex; align-items: center; gap: 7px; min-height: 36px; padding: 0 14px 0 11px; border-radius: 999px; background: color-mix(in oklab, var(--action) 13%, transparent); color: var(--action); font-size: 15px; font-weight: 650; text-align: left; text-decoration: none; transition: background .15s; }
.pastille:hover { background: color-mix(in oklab, var(--action) 24%, transparent); }
.pastille svg { flex: none; }
</style>
