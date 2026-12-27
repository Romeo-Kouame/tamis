<script setup lang="ts">
/* Ce qui a été mesuré, puis ce qui est probable : un trait en pointillé dans la bande où la vraie valeur devrait tomber. */
const { series, debuts, suite, points, unite, ecrire, depuisZero = true, part = false } = defineProps<{
  series: (number | null)[], debuts: string[], suite: string[], points: [number, number, number][], unite: string, ecrire: (v: number) => string, depuisZero?: boolean, /** Une part : l'axe s'écrit en %. */ part?: boolean
}>()
const zone = useTemplateRef('zone'), taille = useTaille(() => zone.value)
const H = 250, PIED = 28, HAUT = 14
const total = computed(() => series.length + points.length), fin = computed(() => series.length - 1)
const crans = computed(() => {
  const v = [...series.filter(x => x !== null), ...points.flat()]
  return graduer(depuisZero ? Math.min(0, ...v) : Math.min(...v), depuisZero ? Math.max(0, ...v) : Math.max(...v), 4)
})
const axe = (v: number) => part ? `${nombre(v * 100)}\u00a0%` : court(v)
const marge = computed(() => Math.max(...crans.value.map(c => axe(c).length)) * 8 + 12)
const x = (i: number) => marge.value + i / Math.max(1, total.value - 1) * (taille.value.l - marge.value - 10)
const y = (v: number) => H - PIED - (v - crans.value[0]!) / ((crans.value.at(-1)! - crans.value[0]!) || 1) * (H - PIED - HAUT)
const place = (i: number, v: number) => `${x(i).toFixed(1)} ${y(v).toFixed(1)}`
const trait = computed(() => series.map((v, i) => v === null ? '' : `${series[i - 1] == null ? 'M' : 'L'}${place(i, v)}`).join(''))
const depart = computed(() => series.at(-1) ?? points[0]?.[0] ?? 0)
const prevu = computed(() => `M${place(fin.value, depart.value)}${points.map((p, i) => `L${place(series.length + i, p[0])}`).join('')}`)
const bande = computed(() => `M${place(fin.value, depart.value)}${points.map((p, i) => `L${place(series.length + i, p[2])}`).join('')}${[...points].reverse().map((p, i) => `L${place(total.value - 1 - i, p[1])}`).join('')}Z`)
const { actif, touche } = useLecture(() => total.value, () => 1, () => {})
function viser(e: PointerEvent) {
  const r = zone.value!.getBoundingClientRect(), i = Math.round((e.clientX - r.left - marge.value) / (r.width - marge.value - 10) * (total.value - 1))
  actif.value = Math.min(total.value - 1, Math.max(0, i))
}
const lu = computed(() => {
  const i = actif.value
  if (i === null) return null
  const p = points[i - series.length], v = p ? p[0] : series[i]!, quand = periode((p ? suite[i - series.length] : debuts[i])!, unite)
  const texte = p ? `autour de ${ecrire(p[0])}, entre ${ecrire(p[1])} et ${ecrire(p[2])}` : v === null ? 'aucune valeur' : ecrire(v)
  return { i, v, texte: `${quand[0]!.toUpperCase()}${quand.slice(1)} : ${texte}` }
})
const noms = computed(() => periodesCourtes([...debuts, ...suite], unite))
/* Sur un écran étroit, trois dates se liraient l'une sur l'autre. */
const dates = computed(() => points.length && x(total.value - 1) - x(fin.value) > 90 ? [0, fin.value, total.value - 1] : [0, total.value - 1])
</script>

<template>
  <div>
    <div ref="zone" class="zone" tabindex="0" role="group" aria-label="Passé et prévision. Les flèches lisent chaque période." @keydown="touche" @blur="actif = null" @pointermove="viser" @pointerdown="viser" @pointerleave="$event.pointerType === 'touch' || (actif = null)">
      <svg v-if="taille.l" :width="taille.l" :height="H" aria-hidden="true">
        <g class="axe"><template v-for="c in crans" :key="c"><line :x1="marge" :x2="taille.l" :y1="y(c)" :y2="y(c)" /><text :x="marge - 8" :y="y(c)" dy=".33em" text-anchor="end">{{ axe(c) }}</text></template></g>
        <path v-if="points.length" class="bande" :d="bande" />
        <path class="serie" :d="trait" />
        <template v-if="points.length"><path class="prevu" :d="prevu" /><circle v-for="(p, i) in points" :key="i" class="point" :cx="x(series.length + i)" :cy="y(p[0])" r="4.5" /></template>
        <text v-for="(i, k) in dates" :key="i" class="date" :x="x(i)" :y="H - 6" :text-anchor="k === 0 ? 'start' : k === dates.length - 1 ? 'end' : 'middle'">{{ noms[i] }}</text>
        <g v-if="lu"><line class="viseur" :x1="x(lu.i)" :x2="x(lu.i)" y1="0" :y2="H - PIED" /><circle v-if="lu.v !== null" class="vise" :cx="x(lu.i)" :cy="y(lu.v)" r="5.5" /></g>
      </svg>
    </div>
    <p class="lu petit num" aria-live="polite">{{ lu?.texte }}</p>
    <ul v-if="points.length" class="cles petit"><li><i class="k1" />Mesuré</li><li><i class="k2" />Probable</li><li><i class="k3" />Là où la vraie valeur devrait tomber, 8 fois sur 10</li></ul>
  </div>
</template>

<style scoped>
.zone { min-height: 250px; border-radius: 8px; touch-action: pan-y; }
svg { display: block; overflow: visible; }
.axe line { stroke: var(--trait); }
text { font-size: 14px; fill: var(--gris); font-variant-numeric: tabular-nums; }
.serie, .prevu { fill: none; stroke: var(--s1); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.prevu { stroke: var(--s2); stroke-width: 2.5; stroke-dasharray: 2 6; }
.bande { fill: var(--s2); opacity: .18; }
.point { fill: var(--s2); stroke: var(--fond); stroke-width: 2; }
.viseur { stroke: var(--champ); }
.vise { fill: var(--encre); stroke: var(--fond); stroke-width: 2; }
.lu { min-height: 24px; text-align: left; font-weight: 600; }
.cles { display: flex; flex-wrap: wrap; gap: 4px 22px; margin: 6px 0 0; padding: 0; list-style: none; }
.cles li { display: inline-flex; align-items: center; gap: 8px; text-align: left; }
.cles i { flex: none; width: 24px; height: 0; border-top: 2.5px solid var(--s1); }
.cles .k2 { border-top: 3px dotted var(--s2); }
.cles .k3 { height: 14px; border: 0; border-radius: 3px; background: color-mix(in oklab, var(--s2) 22%, transparent); }
</style>
