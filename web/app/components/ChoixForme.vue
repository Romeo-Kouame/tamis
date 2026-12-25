<script setup lang="ts" generic="T extends string">
/* Le même choix de forme partout : la pastille glisse, le graphique se transforme. */
import type { Component } from 'vue'

const { options, nom } = defineProps<{ options: { id: T, nom: string, icone: Component }[], nom: string }>()
const choix = defineModel<T>({ required: true })
const racine = useTemplateRef('racine')
const taille = useTaille(() => racine.value)
const pastille = ref({ x: 0, l: 0 })
const marquer = () => {
  const b = racine.value?.querySelector<HTMLElement>('[aria-pressed=true]')
  if (b) pastille.value = { x: b.offsetLeft, l: b.offsetWidth }
}
watch([choix, taille, () => options], marquer, { flush: 'post' })
</script>

<template>
  <div ref="racine" class="formes" role="group" :aria-label="nom">
    <i class="choisi" :style="{ transform: `translateX(${pastille.x}px)`, width: `${pastille.l}px` }" />
    <button v-for="f in options" :key="f.id" type="button" :aria-pressed="choix === f.id" @click="choix = f.id">
      <component :is="f.icone" :size="20" :stroke-width="1.75" aria-hidden="true" /><span>{{ f.nom }}</span>
    </button>
  </div>
</template>

<style scoped>
.formes { position: relative; display: flex; padding: 4px; border-radius: 12px; background: var(--brume); }
button { position: relative; display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 14px; border: 0; border-radius: 9px; background: none; font-weight: 600; cursor: pointer; }
.choisi { position: absolute; inset: 4px auto 4px 0; border-radius: 9px; transition: transform .32s var(--sortie), width .32s var(--sortie); background: var(--surface); box-shadow: inset 0 0 0 1px var(--champ); }
@media (max-width: 820px) { .formes { width: 100%; } button { flex: 1 1 0; justify-content: center; padding: 0 6px; font-size: 14px; } }
@media (max-width: 480px) { svg { display: none; } }
</style>
