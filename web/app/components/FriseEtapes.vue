<script setup lang="ts">
/* Tout le parcours, du fichier aux exports, sur une seule ligne qui reste sous le menu. */
import { Check } from '@lucide/vue'

export interface Etape { id: Mot, nom: string, vue?: string }
const { etapes, ici } = defineProps<{ etapes: readonly Etape[], ici: number }>()
const emit = defineEmits<{ aller: [string] }>()
</script>

<template>
  <nav class="frise" aria-label="Étapes de l'analyse">
    <ol class="w">
      <li v-for="(e, i) in etapes" :key="e.id" :class="{ faite: i < ici, ici: i === ici }" :style="{ '--n': i }">
        <component :is="e.vue ? 'button' : 'span'" :type="e.vue ? 'button' : undefined" class="etape" :data-aide="e.id" :aria-current="i === ici ? 'step' : undefined" @click="e.vue && emit('aller', e.vue)">
          <b class="num" aria-hidden="true"><Check v-if="i < ici" :size="15" :stroke-width="3" /><template v-else>{{ i + 1 }}</template></b>
          <span class="nom">{{ e.nom }}</span><span class="cache">, étape {{ i + 1 }} sur {{ etapes.length }}{{ i < ici ? ', faite' : '' }}</span>
        </component>
        <i v-if="i < etapes.length - 1" class="fil" aria-hidden="true" />
      </li>
    </ol>
  </nav>
</template>

<style scoped>
.frise { position: sticky; top: var(--nav); z-index: 6; background: var(--indigo); color: #d3d8ff; border-bottom: 1px solid #ffffff2e; }
ol { display: flex; align-items: center; height: calc(var(--repere) - 1px); }
li { display: flex; align-items: center; flex: 1 1 auto; gap: 8px; text-align: left; hyphens: manual; }
li:last-child { flex: none; }
.etape { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0; border: 0; border-radius: 10px; background: none; color: inherit; font-size: 15px; white-space: nowrap; }
button.etape { cursor: pointer; }
button.etape:hover { color: #fff; }
span.etape { cursor: help; }
b { display: grid; place-items: center; flex: none; width: 26px; height: 26px; border: 1.5px solid #aab1ff; border-radius: 50%; font-size: 13px; font-weight: 600; transition: background .3s calc(var(--n) * 50ms), color .3s, border-color .3s; }
button.etape:hover b { border-color: #fff; }
.faite b { border-color: transparent; background: #ffffff2b; color: #fff; }
.ici { color: #fff; font-weight: 650; }
.ici b { border-color: var(--citron); background: var(--citron); color: var(--sur-citron); font-weight: 750; animation: posee .5s var(--sortie); }
/* Le fil se remplit jusqu'à l'étape en cours. */
.fil { position: relative; flex: 1; min-width: 6px; height: 2px; margin-right: 8px; border-radius: 1px; background: #ffffff38; }
.fil::after { content: ""; position: absolute; inset: 0; border-radius: inherit; background: var(--citron); transform: scaleX(0); transform-origin: left; transition: transform .35s calc(var(--n) * 50ms) var(--sortie); }
.faite .fil::after { transform: none; }
.frise :focus-visible { outline-color: #fff; }
@keyframes posee { from { transform: translateY(-14px); } }
/* Écran étroit : seule l'étape en cours garde son nom visible ; les autres restent lues par les lecteurs d'écran. */
@media (max-width: 999px) {
  li { gap: 5px; }
  .fil { margin-right: 5px; }
  li:not(.ici) .nom { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .etape { position: relative; }
}
@media (max-width: 480px) { b { width: 24px; height: 24px; } }
@media (max-height: 430px) { .frise { position: relative; top: 0; } }
@media print { .frise { display: none; } }
</style>
