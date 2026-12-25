<script setup lang="ts">
import { Check, Copy } from '@lucide/vue'

const { texte, nom = 'Copier' } = defineProps<{ texte: string, nom?: string }>()
const etat = ref<'' | 'fait' | 'echec'>('')
let minuteur: ReturnType<typeof setTimeout> | undefined
async function copier() {
  clearTimeout(minuteur)
  try {
    await navigator.clipboard.writeText(texte)
    etat.value = 'fait'
  }
  catch {
    etat.value = 'echec'
  }
  minuteur = setTimeout(() => etat.value = '', 2500)
}
onBeforeUnmount(() => clearTimeout(minuteur))
</script>

<template>
  <button class="copier" type="button" @click="copier">
    <component :is="etat === 'fait' ? Check : Copy" :size="18" :stroke-width="1.75" aria-hidden="true" />
    <span aria-live="polite">{{ etat === 'fait' ? 'Copié' : etat === 'echec' ? 'Copie refusée : sélectionnez le texte' : nom }}</span>
  </button>
</template>

<style scoped>
.copier { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 12px; border: 0; border-radius: 8px; background: none; color: inherit; font-weight: 600; cursor: pointer; }
.copier:hover { background: color-mix(in oklab, currentColor 14%, transparent); }
</style>
