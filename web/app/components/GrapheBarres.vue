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
</script>

<template>
  <TransitionGroup tag="ul" name="rang" class="barres">
    <li v-for="b in triees" :key="b.i">
      <button type="button" :aria-pressed="choix.includes(b.i)" :class="{ pale: choix.length && !choix.includes(b.i) }" @click="emit('basculer', b.i)">
        <span class="nom">{{ b.nom }}</span>
        <span class="valeur num">{{ ecrire(b.valeur) }}</span>
        <span class="piste" aria-hidden="true">
          <i :class="{ negatif: b.valeur < 0 }" :style="{ left: `${place(Math.min(0, b.valeur))}%`, width: `${Math.abs(b.valeur) / bornes.etendue * 100}%` }" />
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
.pale .piste { opacity: .35; }
.piste { grid-column: 1 / -1; position: relative; height: 12px; transition: opacity .25s; }
.piste i { position: absolute; inset-block: 0; min-width: 2px; background: var(--s1); border-radius: 0 4px 4px 0; transition: left .5s var(--sortie), width .5s var(--sortie); }
.piste i.negatif { background: var(--s2); border-radius: 4px 0 0 4px; }
.piste b { position: absolute; inset-block: -3px; width: 1px; background: var(--champ); transition: left .5s var(--sortie); }
.rang-move { transition: transform .5s var(--sortie); }
.rang-enter-active { transition: opacity .3s; }
.rang-enter-from { opacity: 0; }
.rang-leave-active { display: none; }
</style>
