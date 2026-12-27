<script setup lang="ts">
/* Une série, et les deux niveaux avant et après la rupture. Sans rupture, la série seule. */
const { series, debuts, unite, ecrire, au = null, avant = 0, apres = 0, depuisZero = true } = defineProps<{
  series: (number | null)[], debuts: string[], unite: string, ecrire: (v: number) => string, au?: number | null, avant?: number, apres?: number, depuisZero?: boolean
}>()
const zone = useTemplateRef('zone'), taille = useTaille(() => zone.value)
const H = 190, PIED = 26, HAUT = 12
const crans = computed(() => {
  const v = series.filter(x => x !== null)
  return graduer(depuisZero ? Math.min(0, ...v) : Math.min(...v), depuisZero ? Math.max(0, ...v) : Math.max(...v), 3)
})
const marge = computed(() => Math.max(...crans.value.map(c => court(c).length)) * 8 + 12)
const x = (i: number) => marge.value + i / Math.max(1, series.length - 1) * (taille.value.l - marge.value - 8)
const y = (v: number) => H - PIED - (v - crans.value[0]!) / ((crans.value.at(-1)! - crans.value[0]!) || 1) * (H - PIED - HAUT)
const trait = computed(() => series.map((v, i) => v === null ? '' : `${series[i - 1] == null ? 'M' : 'L'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(''))
const { actif, touche } = useLecture(() => series.length, () => 1, () => {})
function viser(e: PointerEvent) {
  const r = zone.value!.getBoundingClientRect(), i = Math.round((e.clientX - r.left - marge.value) / (r.width - marge.value - 8) * (series.length - 1))
  actif.value = Math.min(series.length - 1, Math.max(0, i))
}
const lu = computed(() => actif.value === null ? null : { i: actif.value, v: series[actif.value]!, quand: periode(debuts[actif.value]!, unite) })
const noms = computed(() => periodesCourtes(debuts, unite))
const dates = computed(() => [0, ...(au !== null && au > series.length * 0.2 && au < series.length * 0.8 ? [au] : []), series.length - 1])
</script>

<template>
  <div ref="zone" class="zone" tabindex="0" role="group" aria-label="Évolution. Les flèches lisent chaque période." @keydown="touche" @blur="actif = null" @pointermove="viser" @pointerdown="viser" @pointerleave="$event.pointerType === 'touch' || (actif = null)">
    <svg v-if="taille.l" :width="taille.l" :height="H" aria-hidden="true">
      <g class="axe"><template v-for="c in crans" :key="c"><line :x1="marge" :x2="taille.l" :y1="y(c)" :y2="y(c)" /><text :x="marge - 8" :y="y(c)" dy=".33em" text-anchor="end">{{ court(c) }}</text></template></g>
      <rect v-if="au !== null" class="apres" :x="x(au) - 1" y="0" :width="taille.l - x(au) + 1" :height="H - PIED" />
      <path class="serie" :d="trait" />
      <template v-if="au !== null">
        <line class="quand" :x1="x(au)" :x2="x(au)" y1="0" :y2="H - PIED" />
        <line class="niveau" :x1="x(0)" :x2="x(au) - 4" :y1="y(avant)" :y2="y(avant)" /><line class="niveau" :x1="x(au) + 4" :x2="x(series.length - 1)" :y1="y(apres)" :y2="y(apres)" />
      </template>
      <text v-for="(i, k) in dates" :key="i" class="date" :class="{ vise: i === au }" :x="x(i)" :y="H - 6" :text-anchor="k === 0 ? 'start' : k === dates.length - 1 ? 'end' : 'middle'">{{ noms[i] }}</text>
      <g v-if="lu"><line class="viseur" :x1="x(lu.i)" :x2="x(lu.i)" y1="0" :y2="H - PIED" /><circle v-if="lu.v !== null" :cx="x(lu.i)" :cy="y(lu.v)" r="5" /></g>
    </svg>
    <p class="lu petit num" aria-live="polite">{{ lu ? `${lu.quand[0]!.toUpperCase()}${lu.quand.slice(1)} : ${lu.v === null ? 'aucune valeur' : ecrire(lu.v)}` : '' }}</p>
  </div>
</template>

<style scoped>
.zone { position: relative; min-height: 214px; border-radius: 8px; touch-action: pan-y; }
svg { display: block; overflow: visible; }
.axe line { stroke: var(--trait); }
text { font-size: 14px; fill: var(--gris); font-variant-numeric: tabular-nums; }
.date.vise { fill: var(--encre); font-weight: 700; }
.serie { fill: none; stroke: var(--s1); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.apres { fill: var(--action); opacity: .08; }
.quand { stroke: var(--encre); stroke-width: 1.5; }
.niveau { stroke: var(--s2); stroke-width: 3; stroke-linecap: round; }
.viseur { stroke: var(--champ); }
circle { fill: var(--s1); stroke: var(--fond); stroke-width: 2; }
.lu { min-height: 24px; text-align: left; font-weight: 600; }
</style>
