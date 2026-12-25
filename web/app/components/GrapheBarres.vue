<script setup lang="ts">
/* Barres triées. Un clic garde une valeur, un second la retire ; les autres pâlissent sans disparaître. */
const { barres, choix, ecrire } = defineProps<{ barres: { i: number, nom: string, valeur: number }[], choix: number[], ecrire: (v: number) => string }>()
const emit = defineEmits<{ basculer: [number] }>()
const triees = computed(() => [...barres].sort((a, b) => b.valeur - a.valeur || a.i - b.i))
const bornes = computed(() => {
  const bas = Math.min(0, ...barres.map(b => b.valeur)), haut = Math.max(0, ...barres.map(b => b.valeur))
  return { bas, etendue: (haut - bas) || 1 }
})
const place = (v: number) => (v - bornes.value.bas) / bornes.value.etendue * 100
/* La barre remplit la piste et se découpe : sa longueur change sans recalculer la page. */
const coupe = (v: number) => {
  const debut = place(Math.min(0, v)), fin = place(Math.max(0, v)), rond = v < 0 ? '4px 0 0 4px' : '0 4px 4px 0'
  return `inset(0 min(${(100 - fin).toFixed(2)}%, ${(100 - debut).toFixed(2)}% - 2px) 0 ${debut.toFixed(2)}% round ${rond})`
}
</script>

<template>
  <TransitionGroup tag="ul" name="rang" class="barres">
    <li v-for="(b, rang) in triees" :key="b.i" :style="{ '--retard': `${rang / triees.length * 0.44}s` }">
      <button type="button" :aria-pressed="choix.includes(b.i)" :class="{ pale: choix.length && !choix.includes(b.i) }" @click="emit('basculer', b.i)">
        <span class="nom">{{ b.nom }}</span>
        <span class="valeur num">{{ ecrire(b.valeur) }}</span>
        <span class="piste" aria-hidden="true">
          <i :class="{ negatif: b.valeur < 0 }" :style="{ clipPath: coupe(b.valeur) }" />
          <b v-if="bornes.bas < 0" :style="{ left: `${place(0)}%` }" />
        </span>
      </button>
    </li>
  </TransitionGroup>
</template>

<style scoped>
.barres { margin: 0; padding: 0; list-style: none; }
button { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 12px; width: 100%; min-height: 48px; padding: 6px 8px; border: 0; border-radius: 8px; background: none; text-align: left; cursor: pointer; transition: background .15s, opacity .25s; }
button:hover { background: var(--brume); }
button[aria-pressed="true"] { background: var(--brume); }
button[aria-pressed="true"] .nom { font-weight: 700; }
.nom { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.barres:has(button:hover) button:not(:hover) .piste { opacity: .55; }
.barres .pale .piste, .barres:has(button:hover) .pale:not(:hover) .piste { opacity: .35; }
.piste { grid-column: 1 / -1; position: relative; height: 12px; transition: opacity .25s; }
/* La piste hachurée montre la longueur possible ; les barres partent l'une après l'autre. */
.piste::before { content: ''; position: absolute; inset: 0; border-radius: 4px; color: var(--champ); background: var(--hachures); opacity: .3; }
.piste i { position: absolute; inset: 0; background: var(--s1); transition: clip-path .5s var(--sortie); animation: grandir .66s var(--revele) var(--retard) backwards; }
.piste i.negatif { background: var(--s2); }
@keyframes grandir { from { clip-path: inset(0 100% 0 0 round 0 4px 4px 0); } }
.piste b { position: absolute; inset-block: -3px; width: 1px; background: var(--champ); transition: left .5s var(--sortie); }
.rang-move { transition: transform .5s var(--sortie); }
.rang-enter-active { transition: opacity .3s; }
.rang-enter-from { opacity: 0; }
.rang-leave-active { display: none; }
</style>
