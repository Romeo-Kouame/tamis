<script setup lang="ts">
/* Un tableau qui respire : la première colonne et les titres restent en vue, et un bouton l'ouvre en grand. */
import { Maximize2, X } from '@lucide/vue'

/* « seul » : déjà dans une fenêtre, il ne s'agrandit pas. */
const { nom, hauteur = '560px', seul = false } = defineProps<{ nom: string, hauteur?: string, seul?: boolean }>()
const boite = useTemplateRef('boite'), grand = ref(false)
async function agrandir() {
  grand.value = true
  await nextTick()
  boite.value?.showModal()
}
</script>

<template>
  <div class="cadre">
    <button v-if="!seul" class="lien" type="button" @click="agrandir"><Maximize2 :size="18" :stroke-width="2" aria-hidden="true" />Agrandir le tableau<span class="cache"> : {{ nom }}</span></button>
    <div class="defile" tabindex="0" role="region" :aria-label="nom" :style="{ maxHeight: hauteur }"><slot /></div>
    <dialog ref="boite" :aria-label="`${nom}, ${$t('en grand')}`" @close="grand = false" @click.self="boite?.close()">
      <template v-if="grand">
        <div class="tete"><h2>{{ nom }}</h2><button class="btn" type="button" autofocus @click="boite?.close()"><X :size="20" aria-hidden="true" />Fermer</button></div>
        <div class="defile" tabindex="0" role="region" :aria-label="`${nom}, ${$t('en grand')}`"><slot /></div>
      </template>
    </dialog>
  </div>
</template>

<style scoped>
.cadre { --bande: color-mix(in oklab, var(--action) 9%, var(--surface)); display: grid; gap: 10px; min-width: 0; }
.cadre > .lien { justify-self: end; }
.defile { overflow: auto; overscroll-behavior: contain; border: 1px solid var(--champ); border-radius: 14px; background: var(--surface); }
.defile :deep(table) { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 16px; line-height: 1.45; }
.defile :deep(:is(th, td)) { padding: 15px 24px; border: 0; border-bottom: 1px solid var(--trait); text-align: left; white-space: nowrap; background: var(--surface); }
.defile :deep(tbody tr:last-child > *) { border-bottom: 0; }
.defile :deep(.num) { text-align: right; font-variant-numeric: tabular-nums; }
.defile :deep(thead th) { position: sticky; top: 0; z-index: 2; background: var(--bande); color: var(--encre); font-weight: 650; vertical-align: bottom; }
.defile :deep(tr > :first-child) { position: sticky; left: 0; z-index: 1; border-right: 1px solid var(--trait); font-weight: 600; }
.defile :deep(thead tr > :first-child) { z-index: 3; }
.defile :deep(tbody tr:hover > *) { background: var(--bande); }
dialog { width: calc(100vw - 32px); max-width: 1700px; height: fit-content; max-height: calc(100dvh - 32px); padding: clamp(16px, 2.4vw, 32px); border: 0; border-radius: 20px; background: var(--surface); color: var(--encre); }
dialog[open] { display: grid; grid-template-rows: auto minmax(0, 1fr); gap: 18px; animation: parait .24s var(--sortie); }
dialog::backdrop { background: #0b0d20a6; }
dialog .defile :deep(table) { font-size: 18px; }
dialog .defile :deep(:is(th, td)) { padding: 18px 28px; }
.tete { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.tete h2 { font-size: clamp(20px, 2.2vw, 30px); }
.tete .btn { flex: none; width: auto; }
@keyframes parait { from { opacity: 0; transform: translateY(12px) scale(.98); } }
@media (max-width: 600px) {
  .defile :deep(:is(th, td)), dialog .defile :deep(:is(th, td)) { padding: 13px 16px; }
  .defile :deep(tr > :first-child) { max-width: 46vw; white-space: normal; }
}
</style>
