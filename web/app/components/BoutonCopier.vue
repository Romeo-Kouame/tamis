<script setup lang="ts">
import { Check, Copy } from '@lucide/vue'

const { texte, nom = 'Copier' } = defineProps<{ texte: string, nom?: string }>()
const etat = ref<'' | 'fait' | 'echec'>('')
const bouton = useTemplateRef('bouton')
let minuteur: ReturnType<typeof setTimeout> | undefined
async function copier() {
  clearTimeout(minuteur)
  try {
    await navigator.clipboard.writeText(texte)
    etat.value = 'fait'
    balayer()
  }
  catch {
    etat.value = 'echec'
  }
  minuteur = setTimeout(() => etat.value = '', 2500)
}
/* Une lumière passe sur le texte copié : on voit ce qui a été pris. */
function balayer() {
  const lu = bouton.value?.closest('figure, .secret')?.querySelector('code')
  if (!lu || calme()) return
  const lumiere = { backgroundImage: 'linear-gradient(100deg, transparent 20%, color-mix(in oklab, currentColor 34%, transparent) 50%, transparent 80%)', backgroundSize: '60% 100%', backgroundRepeat: 'no-repeat' }
  lu.animate([{ ...lumiere, backgroundPosition: '-160% 0' }, { ...lumiere, backgroundPosition: '260% 0' }], { duration: 900, easing: 'ease-out' })
}
onBeforeUnmount(() => clearTimeout(minuteur))
</script>

<template>
  <button ref="bouton" class="copier" type="button" @click="copier">
    <span class="signe" aria-hidden="true"><Copy :size="18" :stroke-width="1.75" :class="{ vu: etat !== 'fait' }" /><Check :size="18" :stroke-width="2.25" :class="{ vu: etat === 'fait' }" /></span>
    <span aria-live="polite">{{ etat === 'fait' ? $t('Copié') : etat === 'echec' ? $t('Copie refusée : sélectionnez le texte') : $t(nom) }}</span>
  </button>
</template>

<style scoped>
.copier { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 12px; border: 0; border-radius: 8px; background: none; color: inherit; font-weight: 600; cursor: pointer; }
.copier:hover { background: color-mix(in oklab, currentColor 14%, transparent); }
.copier:active { transform: scale(.96); }
.copier { transition: background .15s, transform .25s cubic-bezier(.34, 1.56, .64, 1); }
.signe { display: grid; }
.signe svg { grid-area: 1 / 1; opacity: 0; transform: scale(.4) rotate(-30deg); transition: opacity .2s, transform .4s cubic-bezier(.34, 1.56, .64, 1); }
.signe .vu { opacity: 1; transform: none; }
</style>
